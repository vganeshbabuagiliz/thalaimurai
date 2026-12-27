import pytest
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner
from base64 import b64encode
import json
from app.main import create_app
from app.models import AuthSession, Base, User, Museum, Membership, Exhibit
from datetime import datetime, timedelta, timezone
from hashlib import sha256

SECRET = "test-only-secret-with-at-least-32-characters"
ORIGIN = "http://localhost:3000"


@pytest.fixture
def setup(tmp_path):
    app = create_app("sqlite:///" + str(tmp_path / "test.db"), SECRET, ORIGIN, run_worker=False)
    Base.metadata.create_all(app.state.engine)
    with app.state.sessions() as db:
        db.add_all([User(id="owner", issuer="test", subject="one", display_name="One"), User(id="outsider", issuer="test", subject="two", display_name="Two"), User(id="viewer", issuer="test", subject="three", display_name="Three")])
        db.flush()
        for uid in ("owner", "outsider", "viewer"):
            db.add(AuthSession(id=sha256(("session-" + uid).encode()).hexdigest(), user_id=uid, expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
        db.add(Museum(id="museum", owner_id="owner", title="Synthetic museum"))
        db.flush()
        db.add_all([Membership(museum_id="museum", user_id="owner", role="curator"), Membership(museum_id="museum", user_id="viewer", role="viewer")])
        db.add_all([Exhibit(id="draft", museum_id="museum", title="Fictional lamp"), Exhibit(id="public", museum_id="museum", title="Fictional letter", status="published")])
        db.commit()
    with TestClient(app) as client:
        yield app, client


def signin(client, user):
    payload = b64encode(json.dumps({"auth_id": "session-" + user, "csrf": "test-csrf"}).encode())
    client.cookies.set("thalaimurai_session", TimestampSigner(SECRET).sign(payload).decode(), domain="testserver.local", path="/")


def test_anonymous_and_cross_family_denied(setup):
    _, client = setup
    assert client.get("/api/v1/exhibits/draft").status_code == 401
    signin(client, "outsider")
    assert client.get("/api/v1/museums").json() == []
    response = client.get("/api/v1/exhibits/draft")
    assert response.status_code == 404
    assert "Fictional" not in response.text
    assert client.get("/api/v1/museums/museum/exhibits").status_code == 404


def test_viewer_cannot_read_draft_or_create(setup):
    _, client = setup
    signin(client, "viewer")
    assert client.get("/api/v1/exhibits/draft").status_code == 404
    assert [e["id"] for e in client.get("/api/v1/museums/museum/exhibits").json()] == ["public"]
    headers = {"Origin": ORIGIN, "X-CSRF-Token": "test-csrf"}
    assert client.post("/api/v1/museums/museum/exhibits", json={"title": "No", "identity_confirmed": True}, headers=headers).status_code == 404


def test_csrf_identity_confirmation_and_create(setup):
    _, client = setup
    signin(client, "owner")
    data = {"title": "  A fictional clock  ", "context": "Synthetic test only", "identity_confirmed": True}
    assert client.post("/api/v1/museums/museum/exhibits", json=data).status_code == 403
    headers = {"Origin": ORIGIN, "X-CSRF-Token": "test-csrf"}
    assert client.post("/api/v1/museums/museum/exhibits", json={**data, "identity_confirmed": False}, headers=headers).status_code == 422
    result = client.post("/api/v1/museums/museum/exhibits", json=data, headers=headers)
    assert result.status_code == 201
    assert result.json()["title"] == "A fictional clock"
    assert result.json()["status"] == "draft"
    assert result.headers["cache-control"] == "no-store"
    assert client.post("/api/v1/museums", json={"title": "   "}, headers=headers).status_code == 422


def test_revocation_takes_effect_immediately(setup):
    app, client = setup
    signin(client, "viewer")
    assert client.get("/api/v1/exhibits/public").status_code == 200
    with app.state.sessions() as db:
        db.get(Membership, ("museum", "viewer")).status = "revoked"
        db.commit()
    assert client.get("/api/v1/exhibits/public").status_code == 404


def test_no_mock_login_and_signout(setup):
    _, client = setup
    assert client.get("/api/v1/auth/login").status_code == 503
    signin(client, "owner")
    assert client.post("/api/v1/auth/signout", headers={"Origin": ORIGIN, "X-CSRF-Token": "test-csrf"}).status_code == 200
    assert client.get("/api/v1/me").status_code == 401
    signin(client, "owner")  # Replaying the old signed cookie must still fail.
    assert client.get("/api/v1/me").status_code == 401
