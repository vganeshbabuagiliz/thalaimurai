from datetime import timedelta
from io import BytesIO
from uuid import uuid4

from authlib.integrations.starlette_client import StarletteOAuth2App
from fastapi.testclient import TestClient
from PIL import Image

from app.interviews import now
from app.main import create_app
from app.media import prepare_image
from app.models import Base, ProcessingJob
from test_access import setup, signin, ORIGIN, SECRET  # noqa: F401
from test_interviews import flow, consent, submit  # noqa: F401
from test_story import draft

H = {"Origin": ORIGIN, "X-CSRF-Token": "test-csrf"}


def test_24_megapixel_phone_photo_is_accepted():
    photo = BytesIO()
    Image.new("RGB", (5712, 4284), "white").save(photo, "JPEG")
    assert prepare_image(photo.getvalue(), "image/jpeg")


def test_same_year_worded_differently_is_not_a_disagreement(flow):
    app, owner, c, h, ch, invite, qs, _ = flow
    consent(c, ch); c.post("/api/v1/interview/contribution", data={"text": "Bought in 1978."}, headers=ch); submit(c, ch)
    second = owner.post(f"/api/v1/questions/{qs[0]['id']}/invitations", json={}, headers=h).json()
    c.post("/api/v1/invitations/exchange", json={"token": second["url"].split("#token=")[1]}, headers=ch)
    consent(c, ch); c.post("/api/v1/interview/contribution", data={"text": "Around 1978."}, headers=ch); submit(c, ch)

    def proposal(sources):
        claim = lambda i, value, s: {"id": i, "subject": "lamp", "predicate": "year bought", "value": value, "status": "reported",
                                     "conflict": "", "sources": [{"ref": s["ref"], "excerpt": s["text"]}]}
        a, b = [s for s in sources if s["ref"] != "S0"]
        return {"claims": [claim("a", "1978", a), claim("b", "around 1978", b)], "blocks": [{"text": "Bought in 1978.", "claim_ids": ["a"]}],
                "quest": {"question_en": "Who bought it?", "question_ta": "யார் வாங்கினார்?", "rationale": "", "person": ""}}

    app.state.sarvam_provider.story_output = proposal
    owner.post("/api/v1/exhibits/draft/story/generate", headers={**h, "Idempotency-Key": str(uuid4())})
    app.state.process_jobs_once()
    story = owner.get("/api/v1/exhibits/draft/story").json()["story"]
    assert story["blocks"] and not any(b["locked"] for b in story["blocks"])


def test_second_generate_returns_the_pending_job_and_lease_is_long(flow):
    app, owner, c, h, ch, *_ = flow
    draft(app, owner, c, h, ch)
    ask = lambda: owner.post("/api/v1/exhibits/draft/story/generate", headers={**h, "Idempotency-Key": str(uuid4())}).json()["id"]
    first = ask()
    assert ask() == first
    def slow(sources):
        with app.state.sessions() as db:
            lease = db.get(ProcessingJob, first).lease_until
            assert lease.replace(tzinfo=now().tzinfo) - now() > timedelta(minutes=10)
        raise RuntimeError("secret family words")
    app.state.sarvam_provider.story_output = slow
    app.state.process_jobs_once()


def test_oidc_redirect_and_museum_creators(tmp_path, monkeypatch):
    monkeypatch.setenv("OIDC_DISCOVERY_URL", "https://identity.invalid/.well-known/openid-configuration")
    monkeypatch.setenv("MUSEUM_CREATOR_SUBJECTS", "allowed")
    who = {"sub": "stranger", "iss": "https://identity.invalid"}

    async def token(self, request, **_):
        return {"userinfo": dict(who)}

    monkeypatch.setattr(StarletteOAuth2App, "authorize_access_token", token)
    app = create_app("sqlite:///" + str(tmp_path / "oidc.db"), SECRET, ORIGIN, run_worker=False)
    Base.metadata.create_all(app.state.engine)

    def login(client):
        response = client.get("/api/v1/auth/callback", follow_redirects=False)
        me = client.get("/api/v1/me").json()
        return response.headers["location"], {"Origin": ORIGIN, "X-CSRF-Token": me["csrf_token"]}

    with TestClient(app) as owner, TestClient(app) as relative:
        _, headers = login(owner)
        assert owner.post("/api/v1/museums", json={"title": "No"}, headers=headers).status_code == 403
        who["sub"] = "allowed"
        _, headers = login(owner)
        museum = owner.post("/api/v1/museums", json={"title": "Yes"}, headers=headers).json()["id"]
        url = owner.post(f"/api/v1/museums/{museum}/viewer-invitations", headers=headers).json()["url"]

        who["sub"] = "relative"
        options = relative.get("/api/v1/auth/options").json()
        relative.post("/api/v1/viewer-invitations/exchange", json={"token": url.split("#token=")[1]},
                      headers={"Origin": ORIGIN, "X-CSRF-Token": options["csrf_token"]})
        location, headers = login(relative)
        assert location == "/join"
        assert relative.post("/api/v1/viewer-enrollment", headers=headers).status_code == 200
        location, _ = login(relative)
        assert location == "/"


def test_suspected_disagreement_needs_a_second_look():
    from app.sarvam import Answer, Asked, Grouping, SarvamProvider, Support, Together
    items = [{"id": "c:a", "statement": "lamp | kept in | prayer room", "quotes": ["q1"]},
             {"id": "c:b", "statement": "lamp | placed at | entrance", "quotes": ["q2"]}]
    for compatible, expected in ((True, []), (False, [["c:a", "c:b"]])):
        provider = SarvamProvider()

        def structured(prompt, payload, schema, max_tokens, *_):
            if schema is Support:
                return Support(missing="", supported=True)
            if schema is Grouping:
                return Grouping(questions=[Asked(question="where", answers=[Answer(id=i["id"], answer="x") for i in items], incompatible=True)])
            assert [s["quotes"] for s in payload["statements"]] == [["q1"], ["q2"]]
            return Together(all_can_be_true=compatible)

        provider.structured = structured
        assert provider.verify(items).conflicts == expected
