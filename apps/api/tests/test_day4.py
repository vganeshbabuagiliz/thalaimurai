from datetime import timedelta
from io import BytesIO
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from PIL import Image
from app.models import ViewerInvitation, Membership, Contribution, TranscriptVersion, ClaimSource, Story
from app.interviews import now
from test_access import setup, signin, ORIGIN
from test_interviews import flow
from test_story import draft

H = {"Origin": ORIGIN, "X-CSRF-Token": "test-csrf"}


def invite(client):
    response = client.post("/api/v1/museums/museum/viewer-invitations", headers=H)
    assert response.status_code == 201
    return response.json()


def exchange(client, invitation):
    return client.post("/api/v1/viewer-invitations/exchange", json={"token": invitation["url"].split("#token=")[1]}, headers=H)


def test_viewer_enrollment_is_separate_one_use_and_revocable(setup):
    app, owner = setup; signin(owner, "owner"); inv = invite(owner)
    with app.state.sessions() as db:
        stored = db.get(ViewerInvitation, inv["id"])
        assert inv["url"].split("#token=")[1] != stored.token_hash
    with TestClient(app) as client:
        signin(client, "outsider")
        assert exchange(client, inv).status_code == 200
        assert client.get("/api/v1/viewer-enrollment").json() == {"ready": True}
        assert client.get("/api/v1/exhibits/public").status_code == 404
        assert client.post("/api/v1/viewer-enrollment", headers=H).status_code == 200
        assert client.post("/api/v1/viewer-enrollment", headers=H).status_code == 200
        assert client.get("/api/v1/exhibits/public").status_code == 200
        assert client.get("/api/v1/exhibits/draft").status_code == 404
        assert owner.delete("/api/v1/museums/museum/viewers/outsider", headers=H).status_code == 200
        assert client.get("/api/v1/exhibits/public").status_code == 404
        assert client.post("/api/v1/viewer-enrollment", headers=H).status_code == 404
        assert exchange(client, inv).status_code == 404
        new = invite(owner)
        assert exchange(client, new).status_code == 200
        assert client.post("/api/v1/viewer-enrollment", headers=H).status_code == 200
    signin(owner, "viewer")
    assert exchange(owner, inv).status_code == 404


@pytest.mark.parametrize("mode", ["expired", "revoked", "altered"])
def test_invalid_viewer_tokens_and_pending_enrollment_denied(setup, mode):
    app, owner = setup; signin(owner, "owner"); inv = invite(owner)
    with TestClient(app) as client:
        signin(client, "outsider")
        assert exchange(client, inv).status_code == 200
        if mode == "revoked":
            assert owner.delete(f"/api/v1/viewer-invitations/{inv['id']}", headers=H).status_code == 200
        elif mode == "expired":
            with app.state.sessions() as db:
                db.get(ViewerInvitation, inv["id"]).expires_at = now() - timedelta(seconds=1); db.commit()
        else:
            invalid = "x" * 43
            assert client.post("/api/v1/viewer-invitations/exchange", json={"token": invalid}, headers=H).status_code == 404
        assert client.post("/api/v1/viewer-enrollment", headers=H).status_code == 404
        assert client.get("/api/v1/exhibits/public").status_code == 404


@pytest.mark.parametrize("who", ["viewer", "outsider"])
def test_viewer_management_and_qr_boundaries(setup, who):
    app, client = setup; signin(client, "owner"); inv = invite(client)
    signin(client, who)
    assert client.post("/api/v1/museums/museum/viewer-invitations", headers=H).status_code == 404
    for path in ["/museums/museum/viewers", "/museums/museum/viewer-invitations", "/exhibits/public/qr", "/exhibits/public/qr.png"]:
        assert client.get("/api/v1" + path).status_code == 404
    assert client.delete(f"/api/v1/viewer-invitations/{inv['id']}", headers=H).status_code == 404
    assert client.delete("/api/v1/museums/museum/viewers/viewer", headers=H).status_code == 404


def test_qr_is_stable_no_metadata_or_secret_and_csrf_required(setup, monkeypatch):
    _, client = setup; signin(client, "owner")
    first = client.get("/api/v1/exhibits/public/qr").json()
    assert first == client.get("/api/v1/exhibits/public/qr").json()
    assert first["url"] == ORIGIN + "/?museum=museum&exhibit=public"
    import qrcode
    actual = qrcode.make
    seen = []
    def encode(value, **kwargs):
        seen.append(value); return actual(value, **kwargs)
    monkeypatch.setattr(qrcode, "make", encode)
    result = client.get(first["image_url"])
    assert Image.open(BytesIO(result.content)).format == "PNG"
    assert seen == [first["url"]]
    assert result.headers["cache-control"] == "no-store"
    assert client.post("/api/v1/museums/museum/viewer-invitations").status_code == 403
    assert client.delete("/api/v1/museums/museum/viewers/owner", headers=H).status_code == 404


def test_curator_removal_is_idempotent_and_removes_all_derived_text(flow):
    app, owner, c, h, ch, *_ = flow
    story, token = draft(app, owner, c, h, ch)
    owner.post(f"/api/v1/stories/{story['id']}/approve", json={"revision": 1}, headers=h)
    cid = owner.get("/api/v1/exhibits/draft/contributions").json()[0]["id"]
    signin(owner, "outsider"); assert owner.delete(f"/api/v1/contributions/{cid}", headers=h).status_code == 404
    signin(owner, "viewer"); assert owner.delete(f"/api/v1/contributions/{cid}", headers=h).status_code == 404
    signin(owner, "owner")
    assert owner.delete(f"/api/v1/contributions/{cid}").status_code == 403
    for _ in range(2): assert owner.delete(f"/api/v1/contributions/{cid}", headers=h).json()["access_removed"]
    with app.state.sessions() as db:
        assert db.scalar(select(func.count()).select_from(TranscriptVersion)) == 0
        assert db.scalar(select(func.count()).select_from(ClaimSource)) == 0
        assert db.get(Story, story["id"]).blocks == []
    app.state.process_jobs_once()
    status = owner.get("/api/v1/exhibits/draft/removals").json()[0]
    assert status["storage_complete"] and status["graph_complete"] and status["cleanup_complete"]
    assert c.post("/api/v1/deletion/exchange", json={"token": token}, headers=ch).status_code == 200
    assert c.get("/api/v1/deletion").json()["cleanup_complete"]


def test_graph_requires_authorization_and_age_no_sql_fallback(flow):
    app, owner, c, h, ch, *_ = flow
    draft(app, owner, c, h, ch)
    result = owner.get("/api/v1/exhibits/draft/graph")
    assert result.status_code == 503
    assert "lamp" not in result.text
    signin(owner, "outsider"); assert owner.get("/api/v1/exhibits/draft/graph").status_code == 404
    signin(owner, "viewer"); assert owner.get("/api/v1/exhibits/draft/graph").status_code == 404


def test_graph_outage_keeps_withdrawal_immediate_and_retries_cleanup(flow, monkeypatch):
    from app import graph
    from app.models import ProcessingJob
    app, owner, c, h, ch, *_ = flow
    story, token = draft(app, owner, c, h, ch)
    owner.post(f"/api/v1/stories/{story['id']}/approve", json={"revision": 1}, headers=h)
    monkeypatch.setattr(graph, "enabled", lambda _: True)
    def unavailable(*_): raise RuntimeError("simulated graph outage")
    monkeypatch.setattr(graph, "purge", unavailable)
    c.post("/api/v1/deletion/exchange", json={"token": token}, headers=ch)
    assert c.delete("/api/v1/interview/contribution", headers=ch).status_code == 200
    assert c.get("/api/v1/deletion").json()["graph_complete"] is False
    assert owner.get("/api/v1/exhibits/draft/story").json()["story"]["blocks"] == []
    app.state.process_jobs_once()  # graph outage queues a timed retry
    app.state.process_jobs_once()  # storage can finish independently
    assert c.get("/api/v1/deletion").json()["cleanup_complete"] is False
    monkeypatch.setattr(graph, "purge", lambda *_: None)
    with app.state.sessions() as db:
        job = db.scalar(select(ProcessingJob).where(ProcessingJob.kind == "graph_cleanup"))
        assert job.status == "queued"; job.lease_until = now() - timedelta(seconds=1); db.commit()
    assert app.state.process_jobs_once()
    assert c.get("/api/v1/deletion").json()["cleanup_complete"] is True


def test_removal_redacts_generated_quest_snapshots(flow):
    from app.models import InterviewQuestion, Invitation
    app, owner, c, h, ch, *_ = flow
    story, token = draft(app, owner, c, h, ch)
    invitation = owner.post(f"/api/v1/stories/{story['id']}/quest/invitations", json={}, headers=h).json()
    c.post("/api/v1/deletion/exchange", json={"token": token}, headers=ch)
    c.delete("/api/v1/interview/contribution", headers=ch)
    with app.state.sessions() as db:
        inv = db.get(Invitation, invitation["id"])
        q = db.get(InterviewQuestion, inv.question_id)
        assert inv.revoked_at and not q.active
        assert "Who owned" not in inv.question_en + q.text_en


@pytest.mark.parametrize("value", ["https://example.com", "//example.com", "/\\example.com", "/join#token=secret", "/?token=secret", "/\nexample.com"])
def test_oidc_return_rejects_external_or_capability_urls(value):
    from app.main import safe_auth_return
    assert safe_auth_return(value) == "/"


def test_oidc_return_preserves_stable_exhibit_destination():
    from app.main import safe_auth_return
    value = "/?museum=opaque&exhibit=opaque"
    assert safe_auth_return(value) == value


def test_contributor_and_viewer_capabilities_are_not_interchangeable(flow):
    app, owner, c, h, ch, contributor_inv, *_ = flow
    viewer_inv = owner.post("/api/v1/museums/museum/viewer-invitations", headers=h).json()
    contributor_token = contributor_inv["url"].split("#token=")[1]
    viewer_token = viewer_inv["url"].split("#token=")[1]
    assert c.post("/api/v1/viewer-invitations/exchange", json={"token": contributor_token}, headers=ch).status_code == 404
    assert c.post("/api/v1/invitations/exchange", json={"token": viewer_token}, headers=ch).status_code == 404
