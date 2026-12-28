"""Guest scope is never a family identity. Adversarial ID and media/source swaps."""
import time
from base64 import b64encode
import json
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner
from sqlalchemy import func, select

from app import demo_fixture as f
from app.demo_seed import seed_fixture
from app.demo import SESSION_SECONDS
from app.models import (AuthSession, Asset, ClaimSource, Contribution, DemoRelease, Exhibit,
                        Membership, Museum, ProcessingJob, Story, TranscriptVersion, User)
from test_access import setup, signin, ORIGIN, SECRET
from test_capture import MemoryStore
from test_interviews import wav


@pytest.fixture
def demo(setup, monkeypatch):
    app, client = setup
    store = app.state.image_store = MemoryStore()
    with app.state.sessions() as db:
        seed_fixture(db, store, [wav(), wav()], build_graph=False)
    monkeypatch.setenv("DEMO_ENABLED", "1")
    return app, client, store


def start(client):
    options = client.get("/api/v1/auth/options").json()
    headers = {"Origin": ORIGIN, "X-CSRF-Token": options["csrf_token"]}
    result = client.post("/api/v1/demo/start", headers=headers)
    assert result.status_code == 200, result.text
    return headers


def cookie(client, contents):
    data = b64encode(json.dumps(contents).encode())
    signed = TimestampSigner(SECRET).sign(data).decode()
    client.cookies.set("thalaimurai_session", signed, domain="testserver.local", path="/")


def test_default_off_and_unprovisioned_fail_closed(setup, monkeypatch):
    _, client = setup
    h = {"Origin": ORIGIN, "X-CSRF-Token": client.get("/api/v1/auth/options").json()["csrf_token"]}
    assert client.post("/api/v1/demo/start", headers=h).status_code == 404
    monkeypatch.setenv("DEMO_ENABLED", "1")
    assert client.post("/api/v1/demo/start", headers=h).status_code == 503
    assert "Fictional" not in client.get("/api/v1/demo/museum").text


def test_guest_reads_fixed_fiction_only_without_identity_or_paid_calls(demo):
    app, client, store = demo
    class NoProvider:
        def __getattr__(self, _): raise AssertionError("Guest must never call a model")
    app.state.sarvam_provider = NoProvider()
    assert client.get("/api/v1/demo/museum").status_code == 401
    start(client)
    museum = client.get("/api/v1/demo/museum")
    assert museum.status_code == 200 and museum.json()["id"] == f.MUSEUM_ID
    assert museum.headers["cache-control"] == "no-store"
    story = client.get(f"/api/v1/demo/exhibits/{f.EXHIBIT_ID}/story").json()["story"]
    assert {"1978", "1982"} <= {c["value"] for c in story["claims"]}
    assert story["quest"] is None
    assert "/api/v1/stories/" not in json.dumps(story)
    assert client.get(museum.json()["exhibits"][0]["image_url"]).status_code == 200
    audio = client.get(f"/api/v1/demo/sources/{f.SOURCE_IDS[0]}/audio")
    assert audio.content == wav() and audio.headers["cache-control"] == "no-store"
    assert client.get(f"/api/v1/demo/sources/{f.SOURCE_IDS[0]}/audio", headers={"Range": "bytes=0-9"}).status_code == 206
    assert client.get("/api/v1/me").status_code == 401
    with app.state.sessions() as db:
        assert db.scalar(select(func.count()).select_from(Membership).where(Membership.museum_id == f.MUSEUM_ID)) == 0
        assert db.scalar(select(func.count()).select_from(AuthSession).where(AuthSession.user_id == f.OWNER_ID)) == 0
        assert db.scalar(select(func.count()).select_from(ProcessingJob).where(ProcessingJob.museum_id == f.MUSEUM_ID)) == 0


@pytest.mark.parametrize("private_id", ["draft", "public", "museum", "../public", "unknown"])
def test_demo_path_ids_and_query_parameters_cannot_select_a_family(demo, private_id):
    _, client, _ = demo; start(client)
    for path in [f"/demo/exhibits/{private_id}/story", f"/demo/exhibits/{private_id}/graph", f"/demo/assets/{private_id}/content", f"/demo/sources/{private_id}/audio"]:
        r = client.get("/api/v1" + path)
        assert r.status_code in (404, 405)
        assert "Fictional letter" not in r.text
    r = client.get("/api/v1/demo/museum?museum_id=museum&exhibit_id=public&role=curator")
    assert r.status_code == 200 and r.json()["id"] == f.MUSEUM_ID


def test_all_private_read_and_write_routes_still_require_identity(demo):
    app, client, _ = demo; h = start(client)
    reads = ["/me", "/museums", "/exhibits/public", "/exhibits/draft", "/museums/museum/exhibits",
             "/exhibits/public/story", "/exhibits/public/graph", "/exhibits/public/evidence", "/exhibits/public/contributions",
             "/exhibits/public/qr", "/museums/museum/viewers", "/museums/museum/viewer-invitations",
             f"/exhibits/{f.EXHIBIT_ID}/story", f"/assets/{f.COVER_ID}/content",
             "/assets/private-asset/content", "/assets/private-asset/download", "/stories/private-story/sources/private-source/audio"]
    for path in reads:
        assert client.get("/api/v1" + path).status_code == 401, path
    mutations = [
        ("POST", "/museums", {"title": "No"}),
        ("POST", "/museums/museum/exhibits", {"title": "No", "identity_confirmed": True}),
        ("POST", "/exhibits/public/story/generate", {}),
        ("POST", "/exhibits/public/questions/generate", {}),
        ("POST", "/museums/museum/viewer-invitations", {}),
        ("POST", f"/stories/{f.STORY_ID}/approve", {"revision": 1}),
        ("PATCH", f"/stories/{f.STORY_ID}", {"revision": 1, "blocks": []}),
        ("DELETE", f"/contributions/{f.SOURCE_IDS[0]}", None),
        ("DELETE", "/museums/museum/viewers/viewer", None),
    ]
    for method, path, body in mutations:
        assert client.request(method, "/api/v1" + path, json=body, headers=h).status_code == 401, path
    for method, path in [("POST", "/demo/museum"), ("DELETE", f"/demo/sources/{f.SOURCE_IDS[0]}/audio"), ("POST", f"/demo/exhibits/{f.EXHIBIT_ID}/story/generate")]:
        assert client.request(method, "/api/v1" + path, headers=h).status_code in (404, 405)


def test_start_cannot_request_a_different_scope_or_role(demo):
    _, client, _ = demo
    options = client.get("/api/v1/auth/options").json()
    h = {"Origin": ORIGIN, "X-CSRF-Token": options["csrf_token"]}
    response = client.post("/api/v1/demo/start", json={"museum_id": "museum", "user_id": "owner", "role": "curator"}, headers=h)
    assert response.status_code == 200
    assert client.get("/api/v1/demo/museum").json()["id"] == f.MUSEUM_ID
    assert client.get("/api/v1/me").status_code == 401


@pytest.mark.parametrize("failure", ["expired", "wrong-epoch", "forged-cookie", "disabled", "inactive"])
def test_expiry_revocation_and_cookie_forgery_fail_closed(demo, monkeypatch, failure):
    app, client, _ = demo; start(client)
    if failure in ("expired", "wrong-epoch"):
        with app.state.sessions() as db: epoch = db.get(DemoRelease, f.VERSION).epoch
        cookie(client, {"demo_access": {"epoch": "wrong" if failure == "wrong-epoch" else epoch, "expires": int(time.time()) - 1 if failure == "expired" else int(time.time()) + SESSION_SECONDS}})
    elif failure == "forged-cookie":
        client.cookies.clear(); client.cookies.set("thalaimurai_session", "forged-demo-cookie")
    elif failure == "disabled": monkeypatch.setenv("DEMO_ENABLED", "0")
    else:
        with app.state.sessions() as db: db.get(DemoRelease, f.VERSION).active = False; db.commit()
    for path in ["/demo/museum", f"/demo/exhibits/{f.EXHIBIT_ID}/story", f"/demo/assets/{f.COVER_ID}/content", f"/demo/sources/{f.SOURCE_IDS[0]}/audio"]:
        assert client.get("/api/v1" + path).status_code in (401, 404, 503)


@pytest.mark.parametrize("change", ["private-museum-pointer", "private-source", "unpublished", "extra-exhibit", "private-blob-path", "altered-blob", "changed-script"])
def test_fixture_or_media_drift_cannot_publish_private_data(demo, change):
    app, client, store = demo; start(client)
    with app.state.sessions() as db:
        if change == "private-museum-pointer": db.get(DemoRelease, f.VERSION).museum_id = "museum"
        elif change == "private-source": db.scalar(select(ClaimSource).where(ClaimSource.museum_id == f.MUSEUM_ID)).excerpt = "Secret private-family words"
        elif change == "unpublished": db.get(Exhibit, f.EXHIBIT_ID).status = "draft"
        elif change == "extra-exhibit": db.add(Exhibit(id="extra", museum_id=f.MUSEUM_ID, title="Secret private-family words"))
        elif change == "private-blob-path": db.get(Asset, f.COVER_ID).preview_blob_key = "private-family/blob"
        elif change == "changed-script": db.get(TranscriptVersion, f.fid("transcript-0")).text = "Secret private-family words"
        elif change == "altered-blob": store.objects[f.blob_key(f.COVER_ID, "preview")] = b"Secret private-family words"
        db.commit()
    response = client.get(f"/api/v1/demo/assets/{f.COVER_ID}/content")
    assert response.status_code == 503
    assert "Secret private-family words" not in response.text


def test_csrf_and_demo_exit_do_not_change_private_login(demo):
    _, client, _ = demo
    assert client.post("/api/v1/demo/start").status_code == 403
    signin(client, "owner")
    h = start(client)
    assert client.get("/api/v1/me").json()["id"] == "owner"
    assert client.post("/api/v1/demo/end", headers={**h, "Origin": "https://evil.invalid"}).status_code == 403
    assert client.post("/api/v1/demo/end", headers=h).status_code == 200
    assert client.get("/api/v1/demo/museum").status_code == 401
    assert client.get("/api/v1/me").json()["id"] == "owner"


def test_graph_uses_native_traversal_and_never_reconciles_on_guest_read(demo, monkeypatch):
    import app.demo as routes
    app, client, _ = demo; start(client)
    monkeypatch.setattr(routes, "enabled", lambda _: True)
    monkeypatch.setattr(routes, "connection", lambda _: object())
    seen = []
    def native(conn, graph, exhibit_id, story_id, revision):
        seen.append((graph, exhibit_id, story_id, revision))
        return [f.fid(key) for key, *_ in f.CLAIMS]
    monkeypatch.setattr(routes, "traverse", native)
    response = client.get(f"/api/v1/demo/exhibits/{f.EXHIBIT_ID}/graph")
    assert response.status_code == 200 and response.json()["engine"] == "apache-age"
    assert seen[0][1:] == (f.EXHIBIT_ID, f.STORY_ID, 1)
    monkeypatch.setattr(routes, "traverse", lambda *_: ["private-claim"])
    assert client.get(f"/api/v1/demo/exhibits/{f.EXHIBIT_ID}/graph").status_code == 503


def test_seed_idempotency_and_refusal_to_repurpose_an_existing_museum(setup):
    app, _, = setup; store = MemoryStore()
    with app.state.sessions() as db:
        db.add(Museum(id=f.MUSEUM_ID, owner_id="owner", title="Private family")); db.commit()
        with pytest.raises(RuntimeError, match="Refusing"):
            seed_fixture(db, store, build_graph=False)
    assert not store.objects


def test_interrupted_seed_can_be_run_again(setup):
    app, _ = setup

    class NoOverwrite(MemoryStore):  # like Azure upload_blob(overwrite=False)
        stop = True
        def put(self, key, data, mime):
            assert key not in self.objects, "blob already exists"
            super().put(key, data, mime)
            if self.stop:
                raise KeyboardInterrupt

    store = NoOverwrite()
    with app.state.sessions() as db, pytest.raises(KeyboardInterrupt):
        seed_fixture(db, store, build_graph=False)
    store.stop = False
    with app.state.sessions() as db:
        seed_fixture(db, store, build_graph=False)


def test_changed_fixture_text_needs_a_new_version():
    part = {"original": {"sha256": "", "bytes": 0}}
    rows = f.records({f.COVER_ID: part, **{a: part for a in f.AUDIO_IDS}})
    text = json.dumps({model.__name__: found for model, found in rows.items()}, sort_keys=True)
    # A provisioned demo goes offline if its text changes under the same VERSION.
    assert (f.VERSION, sha256(text.encode()).hexdigest()) == ("fictional-demo-v1", "02c216cfbe97d555606fe4b83f34104b221d70bebd966f88dba871ad494b62c1"), \
        "Demo text changed: bump VERSION in demo_fixture.py, then update this pair."
