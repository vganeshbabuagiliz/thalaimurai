"""TH-11/12/14: real isolated PG/AGE and Blob, deterministic MOCK Sarvam.
Synthetic fixtures only. Cleans its own museum/graph/media. No cloud changes.
Run from repo root with apps/api/.venv/Scripts/python tools/verify_day4.py.
"""
import json
import os
from pathlib import Path
import sys
from io import BytesIO
from datetime import datetime, timezone, timedelta
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "apps/api"), str(ROOT / "apps/api/tests")]
from dotenv import load_dotenv
load_dotenv(ROOT / "apps/api/.env", override=True)
from fastapi.testclient import TestClient
from sqlalchemy import select, delete
from app.main import create_app
from app.models import *
from app.graph import connection, graph_name, cypher
from app.interviews import CONSENT_VERSION, now
from test_interviews import Provider, wav
from app.sarvam import StoryOut

origin = os.environ["PUBLIC_ORIGIN"]
app = create_app(provider=Provider(), run_worker=False)
mid = None
uid = None
report = {"synthetic_only": True, "sarvam": "MOCK (deterministic fixture)", "database": "real PostgreSQL/Apache AGE", "storage": "real private Azurite", "verified_at": datetime.now(timezone.utc).isoformat(), "checks": []}


def ok(response, status=200):
    assert response.status_code == status, (response.request.method, response.request.url.path, response.status_code, response.text[:250])
    return response.json()


def login(client, username):
    h = {"Origin": origin, "X-CSRF-Token": ok(client.get("/api/v1/auth/options"))["csrf_token"]}
    ok(client.post("/api/v1/auth/dev", json={"username": username + "@thalaimurai.local", "password": "thalaimurai-dev"}, headers=h))
    h["X-CSRF-Token"] = ok(client.get("/api/v1/me"))["csrf_token"]
    return h


def tick():
    for _ in range(30):
        if not app.state.process_jobs_once(): return
    raise AssertionError("worker did not drain")


def make_story(sources):
    return {"claims": [
        {"id": str(i), "subject": "Fictional lamp", "predicate": "bought in", "value": year, "status": "reported", "conflict": "purchase-year",
         "sources": [{"ref": s["ref"], "excerpt": s["text"]}]} for i, (s, year) in enumerate(zip(sources[1:], ["1978", "1982"]))],
        "blocks": [], "quest": {"question_en": "Who remembers the purchase?", "question_ta": "யாருக்கு வாங்கியது நினைவிருக்கிறது?", "rationale": "The year is unresolved.", "person": ""}}


try:
    with TestClient(app, base_url=origin) as owner, TestClient(app, base_url=origin) as viewer, TestClient(app, base_url=origin) as outsider:
        h = login(owner, "curator")
        mid = ok(owner.post("/api/v1/museums", json={"title": "Synthetic Day 4 verification"}, headers=h), 201)["id"]
        eid = ok(owner.post(f"/api/v1/museums/{mid}/exhibits", json={"title": "Fictional lamp", "context": "Synthetic object.", "identity_confirmed": True}, headers=h), 201)["id"]
        # Real original audio + normalized storage, mock STT; two differing accounts.
        ok(owner.post(f"/api/v1/exhibits/{eid}/questions/generate", headers={**h, "Idempotency-Key": str(uuid4())}), 202); tick()
        q = ok(owner.get(f"/api/v1/exhibits/{eid}/questions"))[0]
        receipts = []
        for year in ["1978", "1982"]:
            inv = ok(owner.post(f"/api/v1/questions/{q['id']}/invitations", json={"recipient_label": "Fictional relative " + year}, headers=h), 201)
            with TestClient(app, base_url=origin) as c:
                ch = {"Origin": origin, "X-CSRF-Token": ok(c.get("/api/v1/auth/options"))["csrf_token"], "Idempotency-Key": str(uuid4())}
                ok(c.post("/api/v1/invitations/exchange", json={"token": inv["url"].split("#token=")[1]}, headers=ch))
                ok(c.post("/api/v1/interview/consent", json={"accepted": True, "language": "en-IN", "policy_version": CONSENT_VERSION}, headers=ch))
                ok(c.post("/api/v1/interview/contribution", files={"audio": ("synthetic.wav", wav(), "audio/wav")}, headers=ch)); tick()
                version = ok(c.patch("/api/v1/interview/transcript", json={"text": "The lamp was bought in " + year + "."}, headers=ch))["id"]
                receipts.append(ok(c.post("/api/v1/interview/submit", json={"confirmed": True, "transcript_id": version}, headers=ch))["removal_url"])
        app.state.sarvam_provider.story_output = make_story
        ok(owner.post(f"/api/v1/exhibits/{eid}/story/generate", headers={**h, "Idempotency-Key": str(uuid4())}), 202); tick()
        story = ok(owner.get(f"/api/v1/exhibits/{eid}/story"))["story"]
        assert story and len(story["claims"]) == 2
        # Direct native traversal with source and conflict edges, not just relational list.
        graph = ok(owner.get(f"/api/v1/exhibits/{eid}/graph"))
        assert graph["engine"] == "apache-age" and len(graph["relations"]) == 2
        assert {r["status"] for r in graph["relations"]} == {"conflicted"}
        with app.state.sessions() as db:
            conn = connection(db)
            rows = cypher(conn, graph_name(mid), "MATCH (g:ConflictGroup)-[:HAS_ACCOUNT]->(c:Claim)-[:SUPPORTED_BY]->(s:Source) WHERE c.exhibit=$exhibit RETURN c.id", {"exhibit": eid})
            assert len(rows) == 2
            shared = cypher(conn, graph_name(mid), "MATCH (a:Claim)-[:SUBJECT]->(s:Entity)<-[:SUBJECT]-(b:Claim) "
                "WHERE a.exhibit=$exhibit AND a.id<>b.id RETURN a.id LIMIT 4", {"exhibit": eid})
            assert len(shared) == 2
        report["checks"].append("native AGE subject/object/source/conflict traversal")
        assert outsider.get(f"/api/v1/exhibits/{eid}/graph").status_code == 401
        # Enrollment exchanges before sign-in, survives session rotation, explicit acceptance.
        inv = ok(owner.post(f"/api/v1/museums/{mid}/viewer-invitations", headers=h), 201)
        vh = {"Origin": origin, "X-CSRF-Token": ok(viewer.get("/api/v1/auth/options"))["csrf_token"]}
        ok(viewer.post("/api/v1/viewer-invitations/exchange", json={"token": inv["url"].split("#token=")[1]}, headers=vh))
        assert viewer.get(f"/api/v1/exhibits/{eid}").status_code == 401
        vh = login(viewer, "viewer")
        vid = ok(viewer.get("/api/v1/me"))["id"]
        ok(viewer.post("/api/v1/viewer-enrollment", headers=vh))
        assert viewer.get(f"/api/v1/exhibits/{eid}/graph").status_code == 404
        ok(owner.post(f"/api/v1/stories/{story['id']}/approve", json={"revision": story["revision"]}, headers=h))
        vg = ok(viewer.get(f"/api/v1/exhibits/{eid}/graph")); assert len(vg["relations"]) == 2
        audio_url = vg["relations"][0]["sources"][0]["audio_url"]
        assert viewer.get(audio_url).content == wav()
        report["checks"].append("second signed-in viewer enrolls, draft denied, approved graph and original audio allowed")
        oh = {"Origin": origin, "X-CSRF-Token": ok(outsider.get("/api/v1/auth/options"))["csrf_token"]}
        assert outsider.post("/api/v1/viewer-invitations/exchange", json={"token": inv["url"].split("#token=")[1]}, headers=oh).status_code == 404
        qr = ok(owner.get(f"/api/v1/exhibits/{eid}/qr"))
        assert qr["url"] == origin + f"/?museum={mid}&exhibit={eid}" and "token" not in qr["url"]
        png = owner.get(qr["image_url"]); assert png.content.startswith(b"\x89PNG")
        (ROOT / ".local/day4-qr.png").write_bytes(png.content)
        (ROOT / ".local/day4-qr-url.txt").write_text(qr["url"])
        # Optional independent decoder, installed only in local verification tools.
        sys.path.insert(0, str(ROOT / ".local/verify-deps"))
        try:
            import zxingcpp
        except ImportError:
            report["qr_decoder"] = "not installed; PNG encoder/URL checked"
        else:
            from PIL import Image
            decoded = zxingcpp.read_barcode(Image.open(BytesIO(png.content)))
            assert decoded and decoded.text == qr["url"]
            report["qr_decoder"] = "ZXing: exact stable URL decoded"
        # Optional independent decoder, installed only in local verification tools.
        sys.path.insert(0, str(ROOT / ".local/verify-deps"))
        try:
            import zxingcpp
        except ImportError:
            report["qr_decoder"] = "not installed; PNG encoder/URL checked"
        else:
            from PIL import Image
            decoded = zxingcpp.read_barcode(Image.open(BytesIO(png.content)))
            assert decoded and decoded.text == qr["url"]
            report["qr_decoder"] = "ZXing: exact stable URL decoded"
        assert viewer.get(qr["image_url"]).status_code == 404
        assert outsider.get(f"/api/v1/exhibits/{eid}").status_code == 401
        report["checks"].append("stable QR PNG, no secret/PII, unauthorized access and viewer QR management denied")
        ok(owner.delete(f"/api/v1/museums/{mid}/viewers/{vid}", headers=h))
        assert viewer.get(audio_url).status_code == 404
        assert viewer.get(f"/api/v1/exhibits/{eid}/graph").status_code == 404
        assert viewer.post("/api/v1/viewer-enrollment", headers=vh).status_code == 404
        report["checks"].append("membership revocation blocks existing session, audio, graph and enrollment replay")
        # Regrant only through a fresh explicitly-issued invitation.
        reinvite = ok(owner.post(f"/api/v1/museums/{mid}/viewer-invitations", headers=h), 201)
        ok(viewer.post("/api/v1/viewer-invitations/exchange", json={"token": reinvite["url"].split("#token=")[1]}, headers=vh))
        ok(viewer.post("/api/v1/viewer-enrollment", headers=vh))
        answers = ok(owner.get(f"/api/v1/exhibits/{eid}/contributions"))
        assert viewer.delete(f"/api/v1/contributions/{answers[0]['id']}", headers=vh).status_code == 404
        # Cross-family signed-in reader cannot traverse; create distinct identity just for verifier.
        with app.state.sessions() as db:
            u = User(id=new_id(), issuer="verification", subject=uuid4().hex, display_name="Synthetic outsider"); db.add(u); db.commit(); uid = u.id
        def other_actor():
            with app.state.sessions() as db: return db.get(User, uid)
        app.dependency_overrides[app.state.actor_dependency] = other_actor
        assert outsider.get(f"/api/v1/exhibits/{eid}/graph").status_code == 404
        app.dependency_overrides.clear()
        # Curator removal withdraws publication immediately and purges native graph.
        ok(owner.delete(f"/api/v1/contributions/{answers[0]['id']}", headers=h))
        assert viewer.get(audio_url).status_code == 404
        assert viewer.get(f"/api/v1/exhibits/{eid}").status_code == 404
        with app.state.sessions() as db:
            conn = connection(db)
            assert not cypher(conn, graph_name(mid), "MATCH (n) WHERE n.exhibit=$exhibit RETURN n LIMIT 1", {"exhibit": eid})
        tick()
        removals = ok(owner.get(f"/api/v1/exhibits/{eid}/removals")); assert removals[0]["cleanup_complete"]
        # The contributor's own receipt remains usable after curator deletion.
        with TestClient(app, base_url=origin) as c:
            ch = {"Origin": origin, "X-CSRF-Token": ok(c.get("/api/v1/auth/options"))["csrf_token"]}
            for receipt in receipts:
                ok(c.post("/api/v1/deletion/exchange", json={"token": receipt.split("#token=")[1]}, headers=ch))
                ok(c.delete("/api/v1/interview/contribution", headers=ch))
            tick(); assert ok(c.get("/api/v1/deletion"))["cleanup_complete"]
        report["checks"].append("curator and receipt deletion, native projection empty, original/normalized Blob cleanup, idempotency")
        report["result"] = "passed"
except Exception as exc:
    report["result"] = "failed"; report["error"] = f"{type(exc).__name__}: {exc}"[:800]
    raise
finally:
    app.dependency_overrides.clear()
    if mid:
        with app.state.sessions() as db:
            conn = connection(db)
            g = graph_name(mid)
            if conn.execute("SELECT 1 FROM ag_catalog.ag_graph WHERE name=%s", (g,)).fetchone():
                conn.execute("SELECT ag_catalog.drop_graph(%s,true)", (g,))
            keys = [k for a in db.scalars(select(Asset).where(Asset.museum_id == mid)) for k in [a.blob_key, a.preview_blob_key] if k]
            keys += [c.normalized_blob_key for c in db.scalars(select(Contribution).where(Contribution.museum_id == mid)) if c.normalized_blob_key]
            for model in [ViewerInvitation, ClaimSource, Claim, Story, RemovalReceipt, TranscriptVersion, ProcessingJob, Contribution, Invitation, InterviewQuestion, EvidenceRequest, CaptureRequest, Asset, Exhibit, Membership]:
                db.execute(delete(model).where(model.museum_id == mid))
            db.execute(delete(Museum).where(Museum.id == mid)); db.commit()
        for key in keys: app.state.get_storage().delete(key)
    if uid:
        with app.state.sessions() as db:
            db.execute(delete(User).where(User.id == uid)); db.commit()
    (ROOT / ".local/day4-verification.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
