"""Source-linked story drafts. The model proposes; this module keeps only what the sources support."""
import re
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .interviews import CONSENT_VERSION, InviteInput, add_job, audio_response, issue_invitation, job_json
from .sarvam import ProviderError
from .models import Asset, Claim, ClaimSource, Contribution, Exhibit, InterviewQuestion, Invitation, ProcessingJob, Story, TranscriptVersion, User, new_id

CONTEXT_REF = "S0"


def gather_sources(session, item):
    """Curator context plus submitted answers whose consent covers story use. Refs hide names from the provider."""
    sources = []
    if item.context.strip():
        sources.append({"ref": CONTEXT_REF, "contribution_id": None, "label": "Curator description", "text": item.context.strip()})
    rows = session.execute(
        select(Contribution, TranscriptVersion.text, Invitation.recipient_label)
        .join(Invitation, Invitation.id == Contribution.invite_id)
        .join(TranscriptVersion, TranscriptVersion.contribution_id == Contribution.id)
        .where(Contribution.museum_id == item.museum_id, Contribution.exhibit_id == item.id,
               Contribution.state == "submitted", Contribution.deleted_at.is_(None),
               Contribution.consent_version == CONSENT_VERSION, TranscriptVersion.accepted.is_(True))
        .order_by(Contribution.submitted_at, Contribution.id)).all()
    for number, (contribution, text, label) in enumerate(rows, 1):
        sources.append({"ref": f"S{number}", "contribution_id": contribution.id, "label": label or "Relative", "text": text})
    return sources


def quotes(by_ref, proposed):
    """The claim's citations that appear word for word in the source they name."""
    return [(by_ref[c.ref], c.excerpt.strip()) for c in proposed.sources
            if c.ref in by_ref and c.excerpt.strip() and c.excerpt.strip() in by_ref[c.ref]["text"]]


def check_items(sources, output):
    """What the evidence check must judge: a quote existing does not mean it says what the claim says."""
    by_ref = {source["ref"]: source for source in sources}
    items, evidence = [], {}
    for claim in output.claims:
        found = [excerpt for _, excerpt in quotes(by_ref, claim)]
        if found and claim.id not in evidence:
            evidence[claim.id] = found
            items.append({"id": f"c:{claim.id}", "statement": f"{claim.subject} | {claim.predicate} | {claim.value}", "quotes": found})
    for number, block in enumerate(output.blocks):
        cited = [excerpt for ref in block.claim_ids for excerpt in evidence.get(ref, [])]
        if cited:
            items.append({"id": f"b:{number}", "statement": block.text, "quotes": cited})
    return items


def save_story(session, item, sources, output, verdict, model):
    """Persist a draft, dropping every claim whose quote is not verbatim in the source it names."""
    by_ref = {source["ref"]: source for source in sources}
    story = Story(id=new_id(), museum_id=item.museum_id, exhibit_id=item.id, evidence_revision=item.evidence_revision,
                  blocks=[], source_ids=[s["contribution_id"] for s in sources if s["contribution_id"]], model=model)
    scope = {"museum_id": item.museum_id, "exhibit_id": item.id}
    claims, links, reported = {}, [], []
    supported = set(verdict.supported)
    for proposed in output.claims:
        if proposed.id in claims:
            continue
        found = quotes(by_ref, proposed)
        # A verified quote decides the status; the model's own label is only trusted for a gap with no quotes.
        unknown = proposed.status == "unknown" and not proposed.sources
        if not unknown and not (found and f"c:{proposed.id}" in supported):
            continue
        claim = Claim(id=new_id(), story_id=story.id, subject=proposed.subject, predicate=proposed.predicate,
                      value=proposed.value, status="unknown" if unknown else "reported", **scope)
        claims[proposed.id] = claim
        if claim.status != "unknown":
            reported.append((claim, found, proposed.conflict.strip()))
            links += [ClaimSource(claim_id=claim.id, contribution_id=s["contribution_id"], excerpt=excerpt, **scope) for s, excerpt in found]
    # The model often labels only one side, or neither: any claim answering a labelled question, or a
    # differing number (a year, an age) for the same question, joins the disagreement.
    question = lambda c: (c.subject.casefold(), c.predicate.casefold())
    by_label, flagged, values = {}, {}, {}
    for claim, _, label in reported:
        if label:
            flagged[question(claim)] = by_label.setdefault(label, question(claim))
        if any(ch.isdigit() for ch in claim.value):
            values.setdefault(question(claim), set()).add(tuple(re.findall(r"\d+", claim.value)))
    for key, found_values in values.items():
        if len(found_values) > 1:
            flagged.setdefault(key, key)
    groups = {}
    for claim, found, label in reported:
        group = by_label[label] if label else flagged.get(question(claim))
        if group:
            groups.setdefault(group, []).append((claim, found))
    # The check's own disagreements (different buyers, places) are added to the groups found above.
    for number, ids in enumerate(verdict.conflicts):
        members = [(claims[i[2:]], quotes_found) for i in ids if i[2:] in claims for c, quotes_found, _ in reported if c is claims[i[2:]]]
        old = [key for key, group in groups.items() if any(claim is m for claim, _ in group for m, _ in members)]
        merged = [pair for key in old for pair in groups.pop(key)]
        merged += [pair for pair in members if not any(pair[0] is claim for claim, _ in merged)]
        if merged:
            groups[("check", number)] = merged
    blocks = []
    # Disagreements are worded here, not by the model, so no account can be dropped or preferred.
    for number, members in enumerate(groups.values(), 1):
        if len({c.value.casefold() for c, _ in members}) < 2 or len({s["ref"] for _, found in members for s, _ in found}) < 2:
            continue
        for claim, _ in members:
            claim.status, claim.conflict_group = "conflicted", f"memory-{number}"
        accounts = "; ".join(f"“{c.value}” ({', '.join(dict.fromkeys(s['label'] for s, _ in found))})" for c, found in members)
        blocks.append({"id": new_id(), "text": f"Memories differ about {members[0][0].subject}, {members[0][0].predicate}: {accounts}. This is not resolved.",
                       "claim_ids": [c.id for c, _ in members], "locked": True})
    for claim in claims.values():
        if claim.status == "unknown":
            blocks.append({"id": new_id(), "text": f"Not known yet: {claim.subject}, {claim.predicate}.", "claim_ids": [claim.id], "locked": False})
    narrative = []
    for number, block in enumerate(output.blocks):
        cited = [claims[ref].id for ref in block.claim_ids if ref in claims]
        # A block with any unsupported citation may assert the dropped claim, so it is removed whole.
        if f"b:{number}" in supported and cited and len(cited) == len(block.claim_ids) and all(claims[ref].status == "reported" for ref in block.claim_ids):
            narrative.append({"id": new_id(), "text": block.text.strip(), "claim_ids": cited, "locked": False})
    story.blocks = narrative + blocks
    quest = output.quest
    english, tamil = quest.question_en.strip(), quest.question_ta.strip()
    if len(english) >= 5 and len(tamil) >= 5:
        person = quest.person.strip()
        # A suggested person must be named in the evidence; otherwise the curator chooses.
        named = person and any(person.casefold() in source["text"].casefold() for source in sources)
        story.quest = {"en": english, "ta": tamil, "rationale": quest.rationale.strip(), "person": person if named else ""}
    session.add(story)
    session.flush()
    session.add_all(claims.values())
    session.flush()
    session.add_all(links)
    return story


def invalidate(session, contribution):
    """A withdrawn answer takes every story generated from it with it, including claims and quotes."""
    item = session.scalar(select(Exhibit).where(Exhibit.id == contribution.exhibit_id).with_for_update())
    item.evidence_revision += 1
    # Purge the exhibit projection in the same transaction when AGE is healthy.
    # A durable job completes cleanup if AGE is temporarily unavailable; all reads
    # still check the canonical revision and active sources before traversal.
    from .graph import enabled, purge
    if enabled(session):
        try:
            with session.begin_nested():
                purge(session, item)
        except Exception:
            add_job(session, item.museum_id, item.id, "graph_cleanup", contribution.id)
    for story in session.scalars(select(Story).where(Story.exhibit_id == item.id).with_for_update()).all():
        if contribution.id not in story.source_ids:
            continue
        if story.status == "approved":
            item.status = "draft"
        story.status = "withdrawn"
        story.blocks = []
        story.quest = None
        for question in session.scalars(select(InterviewQuestion).where(InterviewQuestion.generation_key == story.id)).all():
            question.active = False
            question.text_en = "Question withdrawn with its source."
            question.text_ta = "Question withdrawn with its source."
            for invite in session.scalars(select(Invitation).where(Invitation.question_id == question.id)).all():
                from .interviews import now
                invite.revoked_at = now()
                invite.question_en = invite.question_ta = "Question withdrawn with its source."
        ids = list(session.scalars(select(Claim.id).where(Claim.story_id == story.id)))
        session.execute(delete(ClaimSource).where(ClaimSource.claim_id.in_(ids)))
        session.execute(delete(Claim).where(Claim.story_id == story.id))


class BlockEdit(BaseModel):
    id: str
    text: str = Field(min_length=1, max_length=2000)


class StoryEdit(BaseModel):
    revision: int
    blocks: list[BlockEdit] = Field(max_length=30)


class Approval(BaseModel):
    revision: int


def register_story_routes(app, db, actor, mutation, membership, storage, secret, origin):
    def check_edits(session, story, edits):
        """A reworded sentence must still be covered by its own quotes."""
        items = []
        for block in story.blocks:
            text = edits.get(block["id"])
            if text is None or text == block["text"] or block["locked"]:
                continue
            found = list(session.scalars(select(ClaimSource.excerpt).where(ClaimSource.claim_id.in_(block["claim_ids"]))))
            if not found:
                raise HTTPException(422, "This sentence has no family source. You can remove it, not reword it.")
            items.append({"id": f"b:{block['id']}", "statement": text, "quotes": found})
        if not items:
            return
        try:
            verdict = app.state.sarvam_provider.verify(items)
        except ProviderError:
            raise HTTPException(503, "Your edit could not be checked against its sources. Nothing was changed. Try again.")
        if not {i["id"] for i in items} <= set(verdict.supported):
            raise HTTPException(422, "This edit says more than its sources do. Keep to what they state, or invite a relative to add it.")

    def access(session, exhibit_id, user, curator=False):
        item = session.get(Exhibit, exhibit_id)
        if not item:
            raise HTTPException(404, "This private resource is unavailable.")
        member = membership(session, item.museum_id, user.id, curator=curator)
        return item, member.role == "curator"

    def locked_draft(session, story_id, user, revision):
        story = session.get(Story, story_id)
        if not story:
            raise HTTPException(404, "This story is unavailable.")
        access(session, story.exhibit_id, user, curator=True)
        item = session.scalar(select(Exhibit).where(Exhibit.id == story.exhibit_id).with_for_update().execution_options(populate_existing=True))
        session.refresh(story, with_for_update=True)
        if story.status != "draft" or story.revision != revision:
            raise HTTPException(409, "This draft has changed. Refresh it before continuing.")
        if story.evidence_revision != item.evidence_revision:
            raise HTTPException(409, "New evidence is available. Create an updated draft and review it.")
        return item, story

    def story_json(session, item, story, curator):
        if not story:
            return None
        labels, audio = {}, {}
        rows = session.execute(select(Contribution, Invitation.recipient_label).join(Invitation, Invitation.id == Contribution.invite_id)
                               .where(Contribution.exhibit_id == item.id, Contribution.deleted_at.is_(None))).all()
        for contribution, label in rows:
            labels[contribution.id] = label or "Relative"
            if contribution.original_asset_id:
                audio[contribution.id] = f"/api/v1/stories/{story.id}/sources/{contribution.id}/audio"
        claims = []
        for claim in session.scalars(select(Claim).where(Claim.story_id == story.id).order_by(Claim.subject, Claim.predicate, Claim.id)).all():
            sources = [{"label": labels.get(s.contribution_id, "Object description from the curator") if s.contribution_id else "Object description from the curator",
                        "excerpt": s.excerpt, "audio_url": audio.get(s.contribution_id)}
                       for s in session.scalars(select(ClaimSource).where(ClaimSource.claim_id == claim.id).order_by(ClaimSource.id)).all()]
            claims.append({"id": claim.id, "subject": claim.subject, "predicate": claim.predicate, "value": claim.value,
                           "status": claim.status, "conflict_group": claim.conflict_group, "sources": sources})
        return {"id": story.id, "status": story.status, "revision": story.revision, "stale": story.evidence_revision != item.evidence_revision,
                "blocks": story.blocks, "claims": claims, "quest": story.quest if curator else None}

    app.state.story_json = story_json

    @app.get("/api/v1/exhibits/{exhibit_id}/story")
    def read_story(exhibit_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        item, curator = access(session, exhibit_id, user)
        query = select(Story).where(Story.exhibit_id == item.id).order_by(Story.created_at.desc())
        published = session.scalar(query.where(Story.status == "approved").limit(1))
        if not curator:
            if item.status != "published":
                raise HTTPException(404, "This private resource is unavailable.")
            return {"story": story_json(session, item, published, False)}
        latest = session.scalar(query.limit(1))
        return {"story": story_json(session, item, latest, True), "published": bool(published)}

    @app.post("/api/v1/exhibits/{exhibit_id}/story/generate", status_code=202, dependencies=[Depends(mutation)])
    def generate(request: Request, exhibit_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        item, _ = access(session, exhibit_id, user, curator=True)
        try:
            key = str(UUID(request.headers.get("Idempotency-Key", "")))
        except ValueError:
            raise HTTPException(400, "Refresh the story screen and try again.")
        if not any(s["contribution_id"] for s in gather_sources(session, item)):
            raise HTTPException(409, "A story needs at least one reviewed family answer recorded under the current consent.")
        # A new answer queues its own draft; a second one would only be paid for twice.
        job = session.scalar(select(ProcessingJob).where(ProcessingJob.exhibit_id == item.id, ProcessingJob.kind == "story",
            ProcessingJob.status.in_(["queued", "running"])).order_by(ProcessingJob.created_at.desc()).limit(1)) \
            or add_job(session, item.museum_id, item.id, "story", user.id + ":" + key)
        if job.exhibit_id != item.id:
            raise HTTPException(409, "This request was already used for another object.")
        session.commit()
        return job_json(job)

    @app.patch("/api/v1/stories/{story_id}", dependencies=[Depends(mutation)])
    def edit_story(story_id: str, data: StoryEdit, user: User = Depends(actor), session: Session = Depends(db)):
        edits = {b.id: b.text.strip() for b in data.blocks}
        # Checked before any row is locked; the revision check below rejects a draft that changed meanwhile.
        found = session.get(Story, story_id)
        if found:
            access(session, found.exhibit_id, user, curator=True)
            check_edits(session, found, edits)
        item, story = locked_draft(session, story_id, user, data.revision)
        current = {b["id"]: b for b in story.blocks}
        if not set(edits) <= set(current) or not all(edits.values()):
            raise HTTPException(422, "Edit or remove existing sentences. New statements need a family source.")
        if any(b["locked"] and edits.get(b["id"]) != b["text"] for b in story.blocks):
            raise HTTPException(422, "Differing memories stay as recorded and cannot be edited or removed.")
        story.blocks = [{**b, "text": edits[b["id"]]} for b in story.blocks if b["id"] in edits]
        story.revision += 1
        session.commit()
        return story_json(session, item, story, True)

    @app.post("/api/v1/stories/{story_id}/approve", dependencies=[Depends(mutation)])
    def approve(story_id: str, data: Approval, user: User = Depends(actor), session: Session = Depends(db)):
        item, story = locked_draft(session, story_id, user, data.revision)
        if not story.blocks:
            raise HTTPException(409, "There is no source-backed text to publish.")
        for other in session.scalars(select(Story).where(Story.exhibit_id == item.id, Story.status == "approved")).all():
            other.status = "superseded"
        story.status = "approved"
        item.status = "published"
        session.commit()
        return story_json(session, item, story, True)

    @app.post("/api/v1/stories/{story_id}/quest/invitations", status_code=201, dependencies=[Depends(mutation)])
    def quest_invitation(story_id: str, data: InviteInput, user: User = Depends(actor), session: Session = Depends(db)):
        story = session.get(Story, story_id)
        if not story:
            raise HTTPException(404, "This story is unavailable.")
        item, _ = access(session, story.exhibit_id, user, curator=True)
        if not story.quest or story.status == "withdrawn" or story.evidence_revision != item.evidence_revision:
            raise HTTPException(409, "New evidence is available. Create an updated draft for a current question.")
        question = session.scalar(select(InterviewQuestion).where(InterviewQuestion.generation_key == story.id, InterviewQuestion.active.is_(True)))
        if not question:
            question = InterviewQuestion(id=new_id(), museum_id=item.museum_id, exhibit_id=item.id, text_en=story.quest["en"],
                                         text_ta=story.quest["ta"], model=story.model, generation_key=story.id)
            session.add(question)
            session.flush()
        return issue_invitation(session, question, data.recipient_label, secret, origin)

    @app.get("/api/v1/stories/{story_id}/sources/{contribution_id}/audio")
    def source_audio(request: Request, story_id: str, contribution_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        story = session.get(Story, story_id)
        if not story:
            raise HTTPException(404, "This recording is unavailable.")
        item, curator = access(session, story.exhibit_id, user)
        cited = session.scalar(select(ClaimSource.id).join(Claim, Claim.id == ClaimSource.claim_id)
                               .where(Claim.story_id == story.id, ClaimSource.contribution_id == contribution_id).limit(1))
        contribution = session.get(Contribution, contribution_id)
        allowed = curator or (story.status == "approved" and item.status == "published")
        if not (allowed and cited and contribution and not contribution.deleted_at and contribution.original_asset_id):
            raise HTTPException(404, "This recording is unavailable.")
        return audio_response(request, storage().get(session.get(Asset, contribution.original_asset_id).blob_key), session.get(Asset, contribution.original_asset_id).mime)
