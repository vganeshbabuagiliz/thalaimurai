"""TH-11: genuine AGE projection/traversal; relational provenance remains canonical.

Only opaque identifiers enter AGE. Every read is authorized, locks the exhibit,
reconciles its projection, and resolves returned claim IDs against live sources.
No SQL/list fallback is used when AGE is unavailable.
"""
import json
import logging
import os
import traceback
from hashlib import sha256
from uuid import uuid4

from fastapi import Depends, HTTPException
from psycopg import sql
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Claim, ClaimSource, Contribution, Exhibit, Story, User


logger = logging.getLogger(__name__)


def failure(exc):
    """Error class, database code and call path only: messages can carry family text."""
    path = " > ".join(f"{os.path.basename(f.filename)}:{f.lineno}" for f in traceback.extract_tb(exc.__traceback__)[-6:])
    return f"{type(exc).__name__} sqlstate={getattr(exc, 'sqlstate', None)} at={path}"


def enabled(session):
    return session.bind.dialect.name == "postgresql" and os.environ.get("AGE_ENABLED") == "1"


def graph_name(museum_id):
    return "m_" + sha256(museum_id.encode()).hexdigest()[:32]


def connection(session):
    preloaded = os.environ.get("AGE_PRELOADED", "0")
    if preloaded not in ("0", "1"):
        raise RuntimeError("AGE_PRELOADED must be 0 or 1")
    conn = session.connection().connection.driver_connection
    # Azure Flexible Server preloads AGE and rejects explicit LOAD for its roles.
    if preloaded == "0":
        conn.execute("LOAD 'age'")
    conn.execute("SET LOCAL search_path=ag_catalog,public")
    conn.execute("SET LOCAL statement_timeout='10s'")
    return conn


def cypher(conn, graph, query, params, columns="v agtype"):
    # Query/columns are fixed code templates. Graph is derived here, never a client name.
    # EXECUTE cannot bind protocol parameters; Literal uses psycopg's SQL quoting.
    name = "th_" + uuid4().hex
    conn.execute(sql.SQL("PREPARE {}(agtype) AS SELECT * FROM ag_catalog.cypher({}, {}, $1) AS ({})").format(
        sql.Identifier(name), sql.Literal(graph), sql.SQL("$$" + query + "$$"), sql.SQL(columns)))
    rows = conn.execute(sql.SQL("EXECUTE {} ({})").format(sql.Identifier(name), sql.Literal(json.dumps(params)))).fetchall()
    conn.execute(sql.SQL("DEALLOCATE {}").format(sql.Identifier(name)))
    return rows


def ensure_graph(conn, museum_id):
    graph = graph_name(museum_id)
    # Serialize first creation across exhibits of the same museum.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (graph,))
    if not conn.execute("SELECT 1 FROM ag_catalog.ag_graph WHERE name=%s", (graph,)).fetchone():
        conn.execute("SELECT ag_catalog.create_graph(%s)", (graph,))
    return graph


def purge(session, item):
    conn = connection(session)
    graph = graph_name(item.museum_id)
    if conn.execute("SELECT 1 FROM ag_catalog.ag_graph WHERE name=%s", (graph,)).fetchone():
        cypher(conn, graph, "MATCH (n) WHERE n.exhibit=$exhibit DETACH DELETE n", {"exhibit": item.id})


def reconcile(session, item, story):
    conn = connection(session)
    graph = ensure_graph(conn, item.museum_id)
    purge(session, item)
    claims = session.scalars(select(Claim).where(Claim.museum_id == item.museum_id,
        Claim.exhibit_id == item.id, Claim.story_id == story.id).order_by(Claim.id).limit(41)).all()
    if len(claims) > 40:
        raise HTTPException(409, "This evidence view exceeds the supported size.")
    for claim in claims:
        sources = session.scalars(select(ClaimSource).where(ClaimSource.claim_id == claim.id)).all()
        # A removed source can never be reprojected, even before asynchronous cleanup.
        if any(s.contribution_id and (not (c := session.get(Contribution, s.contribution_id)) or c.deleted_at or c.state != "submitted") for s in sources):
            raise HTTPException(409, "The evidence changed. Create and review an updated story.")
        params = {"exhibit": item.id, "claim": claim.id, "story": story.id, "revision": item.evidence_revision,
                  "subject": sha256(claim.subject.encode()).hexdigest(), "object": sha256(claim.value.encode()).hexdigest()}
        cypher(conn, graph, "MERGE (e:Exhibit {exhibit:$exhibit, story:$story}) "
               "MERGE (s:Entity {exhibit:$exhibit, id:$subject}) MERGE (o:Entity {exhibit:$exhibit, id:$object}) "
               "CREATE (c:Claim {exhibit:$exhibit, id:$claim, story:$story, revision:$revision}), "
               "(e)-[:HAS_CLAIM]->(c), (c)-[:SUBJECT]->(s), (c)-[:OBJECT]->(o)", params)
        for source in sources:
            cypher(conn, graph, "MATCH (c:Claim) WHERE c.id=$claim AND c.exhibit=$exhibit "
                   "MERGE (s:Source {exhibit:$exhibit, id:$source}) CREATE (c)-[:SUPPORTED_BY]->(s)",
                   {"claim": claim.id, "exhibit": item.id, "source": source.contribution_id or "curator-context"})
        if claim.conflict_group:
            cypher(conn, graph, "MATCH (c:Claim) WHERE c.id=$claim AND c.exhibit=$exhibit "
                   "MERGE (g:ConflictGroup {exhibit:$exhibit, id:$group}) CREATE (g)-[:HAS_ACCOUNT]->(c)",
                   {"claim": claim.id, "exhibit": item.id, "group": story.id + ":" + claim.conflict_group})
    return traverse(conn, graph, item.id, story.id, item.evidence_revision)


def traverse(conn, graph, exhibit_id, story_id, evidence_revision):
    rows = cypher(conn, graph, "MATCH (e:Exhibit)-[:HAS_CLAIM]->(c:Claim)-[:SUBJECT]->(s:Entity), "
                  "(c)-[:OBJECT]->(o:Entity) WHERE e.exhibit=$exhibit AND c.story=$story AND c.revision=$revision "
                  "RETURN c.id LIMIT 40", {"exhibit": exhibit_id, "story": story_id, "revision": evidence_revision})
    return [json.loads(row[0]) if isinstance(row[0], str) else row[0] for row in rows]


def register_graph_routes(app, db, actor, membership):
    @app.get("/api/v1/exhibits/{exhibit_id}/graph")
    def read_graph(exhibit_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        item = session.scalar(select(Exhibit).where(Exhibit.id == exhibit_id).with_for_update())
        if not item:
            raise HTTPException(404, "This private resource is unavailable.")
        member = membership(session, item.museum_id, user.id)
        query = select(Story).where(Story.exhibit_id == item.id).order_by(Story.created_at.desc())
        if member.role != "curator":
            if item.status != "published":
                raise HTTPException(404, "This private resource is unavailable.")
            query = query.where(Story.status == "approved")
        story = session.scalar(query.limit(1))
        if not story or story.status == "withdrawn":
            return {"engine": "apache-age", "relations": [], "story_id": None}
        if story.evidence_revision != item.evidence_revision:
            raise HTTPException(409, "The evidence changed. The graph awaits an updated, reviewed story.")
        if not enabled(session):
            raise HTTPException(503, "The evidence graph is unavailable. Please try again later.")
        try:
            ids = reconcile(session, item, story)
            data = app.state.story_json(session, item, story, member.role == "curator")
            relations = [c for c in data["claims"] if c["id"] in ids]
            if {c["id"] for c in relations} != set(ids):
                raise HTTPException(409, "The evidence changed. Refresh this view.")
            session.commit()
        except HTTPException:
            raise
        except Exception as exc:
            logger.error("graph_read_failed %s", failure(exc))
            session.rollback()
            raise HTTPException(503, "The evidence graph is unavailable. Please try again later.")
        return {"engine": "apache-age", "story_id": story.id, "evidence_revision": item.evidence_revision, "relations": relations}
