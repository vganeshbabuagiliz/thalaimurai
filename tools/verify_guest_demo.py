"""Real local AGE/Blob guest-access check. No provider calls or actual family data.

Provision tools/seed_demo.py first. The synthetic showcase is preserved; this tool
removes only its own private sentinel rows/blobs after testing denial of access.
"""
from pathlib import Path
import json
import os
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api"))
from dotenv import load_dotenv
load_dotenv(ROOT / "apps/api/.env", override=True)
os.environ.update(APP_ENV="test", DEV_AUTH_ENABLED="0", DEMO_ENABLED="1")
os.environ.pop("OIDC_DISCOVERY_URL", None)
from fastapi.testclient import TestClient
from sqlalchemy import select, delete, func
from app.main import create_app
from app.models import Asset, Exhibit, Museum, User, ProcessingJob, Membership, new_id
from app.demo_fixture import EXHIBIT_ID, MUSEUM_ID, COVER_ID, SOURCE_IDS, VERSION
from app.demo import validate_release
from app.graph import connection, graph_name, cypher


class NoProvider:
    def __getattr__(self, name):
        raise AssertionError("Guest browse attempted a paid/provider operation")


app = create_app(session_secret="isolated-guest-verification-secret-at-least-32", public_origin="https://demo.test", provider=NoProvider(), run_worker=False)
report = {"verified_at": datetime.now(timezone.utc).isoformat(), "database": "real isolated PostgreSQL/AGE", "storage": "private Azurite", "provider_calls": "forbidden by test adapter", "checks": []}
uid, mid, eid, aid = [new_id() for _ in range(4)]
key = "verification-private/" + aid
created = False


def ok(response):
    assert response.status_code == 200, (response.request.url.path, response.status_code, response.text[:200])
    return response.json()


try:
    with app.state.sessions() as db:
        validate_release(db)
        db.add(User(id=uid, issuer="synthetic-private-test", subject=uid, display_name="Private test sentinel")); db.flush()
        db.add(Museum(id=mid, owner_id=uid, title="PRIVATE_SENTINEL_MUSEUM")); db.flush()
        db.add(Exhibit(id=eid, museum_id=mid, title="PRIVATE_SENTINEL_EXHIBIT", context="Never expose through demo", status="published")); db.flush()
        db.add(Asset(id=aid, museum_id=mid, exhibit_id=eid, blob_key=key, preview_blob_key=key, mime="image/jpeg", source_label="PRIVATE_SENTINEL_MEDIA", kind="cover"))
        db.commit(); created = True
    app.state.get_storage().put(key, b"PRIVATE_SENTINEL_MEDIA_BYTES", "image/jpeg")
    with TestClient(app, base_url="https://demo.test") as guest:
        options = ok(guest.get("/api/v1/auth/options"))
        assert not options["development_login"]
        h = {"Origin": "https://demo.test", "X-CSRF-Token": options["csrf_token"]}
        assert guest.get("/api/v1/demo/museum").status_code == 401
        start = guest.post("/api/v1/demo/start", json={"museum_id": mid, "role": "curator"}, headers=h)
        ok(start); assert "secure" in start.headers["set-cookie"].lower() and "httponly" in start.headers["set-cookie"].lower()
        museum = ok(guest.get("/api/v1/demo/museum")); assert museum["id"] == MUSEUM_ID
        image = guest.get(museum["exhibits"][0]["image_url"]); assert image.status_code == 200 and image.content[:2] == b"\xff\xd8"
        story = ok(guest.get(f"/api/v1/demo/exhibits/{EXHIBIT_ID}/story"))["story"]
        assert {"1978", "1982"} <= {c["value"] for c in story["claims"]}
        def node_count():
            with app.state.sessions() as db:
                return cypher(connection(db), graph_name(MUSEUM_ID), "MATCH (n) RETURN count(n)", {})[0][0]
        before = node_count()
        graph = ok(guest.get(f"/api/v1/demo/exhibits/{EXHIBIT_ID}/graph"))
        assert graph["engine"] == "apache-age" and len(graph["relations"]) == 6
        assert node_count() == before
        for source in SOURCE_IDS:
            audio = guest.get(f"/api/v1/demo/sources/{source}/audio")
            assert audio.status_code == 200 and audio.content[:4] == b"RIFF" and len(audio.content) > 1000
            assert guest.get(f"/api/v1/demo/sources/{source}/audio", headers={"Range": "bytes=0-99"}).status_code == 206
        report["checks"].append("credential-free secure guest cookie, fictional gallery/story, native graph read without regeneration, sealed image and synthetic voice range playback")
        for path in ["/me", "/museums", f"/museums/{mid}/exhibits", f"/exhibits/{eid}", f"/assets/{aid}/content", f"/exhibits/{eid}/story", f"/exhibits/{eid}/graph", f"/assets/{COVER_ID}/content"]:
            denied = guest.get("/api/v1" + path)
            assert denied.status_code == 401 and "PRIVATE_SENTINEL" not in denied.text
        for path in [f"/demo/exhibits/{eid}/story", f"/demo/exhibits/{eid}/graph", f"/demo/assets/{aid}/content", f"/demo/sources/{aid}/audio"]:
            denied = guest.get("/api/v1" + path)
            assert denied.status_code == 404 and "PRIVATE_SENTINEL" not in denied.text
        assert guest.post("/api/v1/museums", json={"title": "No"}, headers=h).status_code == 401
        assert guest.post(f"/api/v1/exhibits/{EXHIBIT_ID}/story/generate", headers=h).status_code == 401
        assert guest.delete(f"/api/v1/contributions/{SOURCE_IDS[0]}", headers=h).status_code == 401
        report["checks"].append("private published exhibit/image/story/graph denied; demo ID swaps denied; writes/provider actions denied")
        with app.state.sessions() as db:
            assert db.scalar(select(func.count()).select_from(Membership).where(Membership.museum_id == MUSEUM_ID)) == 0
            assert db.scalar(select(func.count()).select_from(ProcessingJob).where(ProcessingJob.museum_id == MUSEUM_ID)) == 0
        os.environ["DEMO_ENABLED"] = "0"
        assert guest.get("/api/v1/demo/museum").status_code == 404
        assert guest.get(f"/api/v1/demo/sources/{SOURCE_IDS[0]}/audio").status_code == 404
        os.environ["DEMO_ENABLED"] = "1"
        ok(guest.post("/api/v1/demo/end", headers=h))
        assert guest.get("/api/v1/demo/museum").status_code == 401
        report["checks"].append("no family membership or jobs created; configuration kill switch and explicit guest exit revoke reads")
    report["result"] = "passed"
except Exception as exc:
    report["result"] = "failed"; report["error"] = f"{type(exc).__name__}: {exc}"[:500]
    raise
finally:
    if created:
        app.state.get_storage().delete(key)
        with app.state.sessions() as db:
            for model, identity in [(Asset, aid), (Exhibit, eid), (Museum, mid), (User, uid)]:
                db.execute(delete(model).where(model.id == identity))
            db.commit()
    (ROOT / ".local/guest-demo-verification.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    app.state.engine.dispose()
