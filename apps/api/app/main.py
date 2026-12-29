import os
import asyncio
from contextlib import suppress
import secrets
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from contextlib import asynccontextmanager
from urllib.parse import urlparse, parse_qs

from authlib.integrations.starlette_client import OAuth
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, File, Form, UploadFile
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

from .evidence import register_evidence_routes
from .interviews import register_interview_routes
from .jobs import worker, process_one
from .story import register_story_routes
from .graph import register_graph_routes
from .viewers import register_viewer_routes
from .demo import configured as demo_configured, register_demo_routes
from .sarvam import SarvamProvider
from .email_auth import register_email_auth, smtp_send, enabled as email_enabled, ISSUER as EMAIL_ISSUER
from .models import CaptureRequest, Asset, AuthSession, Exhibit, Membership, Museum, User, ViewerInvitation, new_id
from .media import AzureImageStore, CaptureBodyLimit, MAX_IMAGE_BYTES, MediaUnavailable, prepare_image

load_dotenv()


def safe_auth_return(value):
    if len(value) > 300 or "\\" in value or any(ord(c) < 32 for c in value):
        return "/"
    target = urlparse(value)
    if target.scheme or target.netloc or target.fragment or target.path != "/":
        return "/"
    query = parse_qs(target.query)
    if not set(query) <= {"museum", "exhibit"}:
        return "/"
    return value


class DevLoginInput(BaseModel):
    username: str = Field(max_length=120)
    password: str = Field(max_length=120)


class MuseumInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value):
        if not value.strip():
            raise ValueError("Enter a name")
        return value.strip()


class ExhibitInput(MuseumInput):
    title: str = Field(min_length=1, max_length=160)
    context: str = Field(default="", max_length=5000)
    identity_confirmed: bool


class ExhibitOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    museum_id: str
    title: str
    context: str
    status: str
    cover_asset_id: str | None = None


def create_app(database_url=None, session_secret=None, public_origin=None, image_store=None, provider=None, run_worker=True):
    database_url = database_url or os.environ.get("DATABASE_URL")
    session_secret = session_secret or os.environ.get("SESSION_SECRET", "")
    origin = (public_origin or os.environ.get("PUBLIC_ORIGIN", "http://localhost:3000")).rstrip("/")
    if not database_url or len(session_secret) < 32 or session_secret.startswith("replace-"):
        raise RuntimeError("Configure DATABASE_URL and a random SESSION_SECRET of at least 32 characters")
    parsed = urlparse(origin)
    if parsed.scheme != "https" and parsed.hostname not in ("localhost", "127.0.0.1"):
        raise RuntimeError("PUBLIC_ORIGIN must use HTTPS outside loopback development")
    dev_auth = os.environ.get("DEV_AUTH_ENABLED") == "1"
    if dev_auth and (os.environ.get("APP_ENV") != "development" or parsed.scheme != "http" or parsed.hostname not in ("localhost", "127.0.0.1")):
        raise RuntimeError("Development sign-in requires APP_ENV=development and an HTTP loopback PUBLIC_ORIGIN")
    engine = create_engine(database_url, pool_pre_ping=True)
    sessions = sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(app):
        task=asyncio.create_task(worker(app)) if run_worker else None
        try:yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):await task
            engine.dispose()

    app = FastAPI(title="Thalaimurai", lifespan=lifespan)
    app.state.engine = engine
    app.state.sessions = sessions
    app.state.image_store = image_store
    app.state.sarvam_provider = provider or SarvamProvider()
    app.state.send_login_code = smtp_send
    if email_enabled() and not all(os.environ.get(key) for key in ("SMTP_HOST", "SMTP_FROM", "SMTP_USERNAME", "SMTP_PASSWORD")):
        raise RuntimeError("Configure SMTP settings before enabling email sign-in")
    app.state.process_jobs_once = lambda: process_one(app)
    app.add_middleware(CaptureBodyLimit)
    app.add_middleware(SessionMiddleware, secret_key=session_secret, session_cookie="thalaimurai_session", https_only=parsed.scheme == "https", same_site="lax", max_age=3600)
    creators = {s.strip() for s in os.environ.get("MUSEUM_CREATOR_SUBJECTS", "").split(",") if s.strip()}
    oauth = OAuth()
    discovery = os.environ.get("OIDC_DISCOVERY_URL")
    if discovery:
        oauth.register("identity", server_metadata_url=discovery, client_id=os.environ.get("OIDC_CLIENT_ID"), client_secret=os.environ.get("OIDC_CLIENT_SECRET"), client_kwargs={"scope": "openid profile"})

    @app.middleware("http")
    async def privacy_headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(HTTPException)
    async def safe_error(request, exc):
        return JSONResponse(status_code=exc.status_code, content={"code": f"http_{exc.status_code}", "message": str(exc.detail), "retryable": exc.status_code >= 500})

    def db():
        with sessions() as session:
            yield session

    def actor(request: Request, session: Session = Depends(db)):
        raw_id = request.session.get("auth_id", "")
        auth_session = session.get(AuthSession, sha256(raw_id.encode()).hexdigest()) if raw_id else None
        if auth_session is None:
            raise HTTPException(401, "Sign in to access your private museum.")
        expires = auth_session.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        user = session.get(User, auth_session.user_id) if expires > datetime.now(timezone.utc) else None
        if not user or (user.issuer == "urn:thalaimurai:development" and not dev_auth):
            raise HTTPException(401, "Sign in to access your private museum.")
        if user.issuer == EMAIL_ISSUER and not email_enabled():
            raise HTTPException(401, "Sign in to access your private museum.")
        return user

    app.state.actor_dependency = actor

    def mutation(request: Request):
        expected = request.session.get("csrf")
        supplied = request.headers.get("X-CSRF-Token", "")
        if request.headers.get("origin") != origin or not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
            raise HTTPException(403, "Refresh this page and try again.")

    def membership(session, museum_id, user_id, curator=False):
        member = session.get(Membership, (museum_id, user_id))
        if not member or member.status != "active" or (curator and member.role != "curator"):
            raise HTTPException(404, "This private resource is unavailable.")
        return member

    def start_session(request, session, user):
        old_id = request.session.get("auth_id", "")
        old = session.get(AuthSession, sha256(old_id.encode()).hexdigest()) if old_id else None
        if old:
            session.delete(old)
        raw_id = secrets.token_urlsafe(32)
        session.add(AuthSession(id=sha256(raw_id.encode()).hexdigest(), user_id=user.id, expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
        session.commit()
        viewer_invite = request.session.get("viewer_invite")
        request.session.clear()
        request.session.update(auth_id=raw_id, csrf=secrets.token_urlsafe(32))
        if viewer_invite:
            request.session["viewer_invite"] = viewer_invite

    def serialize_exhibit(session, item):
        asset = session.scalar(select(Asset).where(Asset.museum_id == item.museum_id, Asset.exhibit_id == item.id, Asset.kind == "cover", Asset.preview_blob_key.is_not(None)))
        return {"id": item.id, "museum_id": item.museum_id, "title": item.title, "context": item.context, "status": item.status, "cover_asset_id": asset.id if asset else None}

    def storage():
        if app.state.image_store is None:
            app.state.image_store = AzureImageStore(os.environ.get("AZURE_STORAGE_CONNECTION_STRING"), os.environ.get("AZURE_STORAGE_CONTAINER", "thalaimurai-private"))
        return app.state.image_store

    @app.exception_handler(MediaUnavailable)
    async def media_error(request, exc):
        return JSONResponse({"code": "storage_unavailable", "message": str(exc), "retryable": True}, status_code=503)

    @app.get("/api/v1/auth/options")
    def auth_options(request: Request):
        if "csrf" not in request.session:
            request.session["csrf"] = secrets.token_urlsafe(32)
        return {"development_login": dev_auth, "oidc_login": bool(discovery), "email_login": email_enabled(), "csrf_token": request.session["csrf"], "demo_enabled": demo_configured()}

    register_email_auth(app, db, mutation, start_session, safe_auth_return, session_secret)

    @app.post("/api/v1/auth/dev", dependencies=[Depends(mutation)])
    def dev_login(request: Request, data: DevLoginInput, session: Session = Depends(db)):
        if not dev_auth:
            raise HTTPException(404, "This resource is unavailable.")
        account = {"curator@thalaimurai.local": ("fixed-curator", "Development curator"), "viewer@thalaimurai.local": ("fixed-viewer", "Development viewer")}.get(data.username)
        if not account or not secrets.compare_digest(data.password.encode(), b"thalaimurai-dev"):
            raise HTTPException(401, "Check the development username and password.")
        user = session.scalar(select(User).where(User.issuer == "urn:thalaimurai:development", User.subject == account[0]))
        if not user:
            user = User(issuer="urn:thalaimurai:development", subject=account[0], display_name=account[1])
            session.add(user)
            session.flush()
        start_session(request, session, user)
        return {"signed_in": True, "mode": "development"}

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/v1/auth/login")
    async def login(request: Request):
        if not discovery:
            raise HTTPException(503, "Sign-in is not configured yet.")
        request.session["auth_return_to"] = safe_auth_return(request.query_params.get("next", "/"))
        return await oauth.identity.authorize_redirect(request, origin + "/api/v1/auth/callback")

    @app.get("/api/v1/auth/callback")
    async def callback(request: Request, session: Session = Depends(db)):
        if not discovery:
            raise HTTPException(503, "Sign-in is not configured yet.")
        try:
            token = await oauth.identity.authorize_access_token(request)
            info = token.get("userinfo")
            if not info or not info.get("sub") or not info.get("iss"):
                raise ValueError("Missing verified identity")
        except Exception:
            raise HTTPException(401, "Sign-in could not be completed. Please try again.")
        user = session.scalar(select(User).where(User.issuer == info["iss"], User.subject == info["sub"]))
        if user is None:
            user = User(issuer=info["iss"], subject=info["sub"], display_name=str(info.get("name", "Family member"))[:120])
            session.add(user)
            session.commit()
        target = safe_auth_return(request.session.pop("auth_return_to", "/"))
        start_session(request, session, user)
        pending = session.get(ViewerInvitation, request.session.get("viewer_invite", ""))
        if pending and pending.redeemed_by:
            request.session.pop("viewer_invite")
        return RedirectResponse("/join" if request.session.get("viewer_invite") else target)

    @app.get("/api/v1/me")
    def me(request: Request, user: User = Depends(actor)):
        if "csrf" not in request.session:
            request.session["csrf"] = secrets.token_urlsafe(32)
        return {"id": user.id, "display_name": user.display_name, "csrf_token": request.session["csrf"], "development": user.issuer == "urn:thalaimurai:development"}

    @app.post("/api/v1/auth/signout", dependencies=[Depends(mutation)])
    def signout(request: Request, session: Session = Depends(db)):
        raw_id = request.session.get("auth_id", "")
        auth_session = session.get(AuthSession, sha256(raw_id.encode()).hexdigest()) if raw_id else None
        if auth_session:
            session.delete(auth_session)
            session.commit()
        request.session.clear()
        return {"signed_out": True}

    @app.get("/api/v1/museums")
    def museums(user: User = Depends(actor), session: Session = Depends(db)):
        rows = session.execute(select(Museum, Membership.role).join(Membership, Membership.museum_id == Museum.id).where(Membership.user_id == user.id, Membership.status == "active")).all()
        return [{"id": museum.id, "title": museum.title, "role": role} for museum, role in rows]

    @app.post("/api/v1/museums", status_code=201, dependencies=[Depends(mutation)])
    def create_museum(data: MuseumInput, user: User = Depends(actor), session: Session = Depends(db)):
        if user.issuer == EMAIL_ISSUER and user.subject not in {e.strip().lower() for e in os.environ.get("MUSEUM_CREATOR_EMAILS", "").split(",") if e.strip()}:
            raise HTTPException(403, "This account cannot create a museum. Ask the owner for access.")
        # A public identity provider lets strangers sign in; a museum unlocks paid AI calls.
        if discovery and user.issuer != "urn:thalaimurai:development" and user.subject not in creators:
            raise HTTPException(403, "This account cannot create a museum. Ask the owner for access.")
        museum = Museum(title=data.title, owner_id=user.id)
        session.add(museum)
        session.flush()
        session.add(Membership(museum_id=museum.id, user_id=user.id, role="curator"))
        session.commit()
        return {"id": museum.id, "title": museum.title, "role": "curator"}

    @app.get("/api/v1/museums/{museum_id}/exhibits", response_model=list[ExhibitOutput])
    def exhibits(museum_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        member = membership(session, museum_id, user.id)
        query = select(Exhibit).where(Exhibit.museum_id == museum_id)
        if member.role != "curator":
            query = query.where(Exhibit.status == "published")
        return [serialize_exhibit(session, item) for item in session.scalars(query.order_by(Exhibit.created_at.desc())).all()]

    @app.post("/api/v1/museums/{museum_id}/exhibits", status_code=201, response_model=ExhibitOutput, dependencies=[Depends(mutation)])
    def create_exhibit(museum_id: str, data: ExhibitInput, user: User = Depends(actor), session: Session = Depends(db)):
        membership(session, museum_id, user.id, curator=True)
        if not data.identity_confirmed:
            raise HTTPException(422, "Confirm the object's identity before saving.")
        exhibit = Exhibit(museum_id=museum_id, title=data.title, context=data.context)
        session.add(exhibit)
        session.commit()
        return serialize_exhibit(session, exhibit)

    @app.get("/api/v1/exhibits/{exhibit_id}", response_model=ExhibitOutput)
    def exhibit(exhibit_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        item = session.get(Exhibit, exhibit_id)
        if not item:
            raise HTTPException(404, "This private resource is unavailable.")
        member = membership(session, item.museum_id, user.id)
        if member.role != "curator" and item.status != "published":
            raise HTTPException(404, "This private resource is unavailable.")
        return serialize_exhibit(session, item)

    @app.post("/api/v1/museums/{museum_id}/exhibits/capture", status_code=201, response_model=ExhibitOutput, dependencies=[Depends(mutation)])
    def capture(request: Request, museum_id: str, title: str = Form(..., min_length=1, max_length=160), context: str = Form("", max_length=5000), identity_confirmed: bool = Form(...), image: UploadFile = File(...), user: User = Depends(actor), session: Session = Depends(db)):
        membership(session, museum_id, user.id, curator=True)
        if not title.strip() or not identity_confirmed:
            raise HTTPException(422, "Enter an object name and confirm its description.")
        raw = image.file.read(MAX_IMAGE_BYTES + 1)
        if len(raw) > MAX_IMAGE_BYTES:
            raise HTTPException(413, "Choose an image up to 10 MB.")
        try:
            preview = prepare_image(raw, image.content_type)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        request_key = request.headers.get("Idempotency-Key", "")
        try:
            from uuid import UUID
            request_key = str(UUID(request_key))
        except ValueError:
            raise HTTPException(400, "Refresh the object form before trying again.")
        import json
        fingerprint = sha256(json.dumps([museum_id, title.strip(), context, sha256(raw).hexdigest()]).encode()).hexdigest()
        existing = session.get(CaptureRequest, (user.id, request_key))
        if existing:
            if existing.fingerprint != fingerprint or existing.museum_id != museum_id:
                raise HTTPException(409, "This upload request was already used. Open a new object form.")
            return serialize_exhibit(session, session.get(Exhibit, existing.exhibit_id))
        store = storage()
        item = Exhibit(id=new_id(), museum_id=museum_id, title=title.strip(), context=context)
        asset_id = new_id()
        original_key = f"{museum_id}/{item.id}/{asset_id}/original"
        preview_key = f"{museum_id}/{item.id}/{asset_id}/preview.jpg"
        stored_keys = []
        try:
            store.put(original_key, raw, image.content_type)
            stored_keys.append(original_key)
            store.put(preview_key, preview, "image/jpeg")
            stored_keys.append(preview_key)
            session.add(item)
            session.flush()
            session.add(Asset(id=asset_id, museum_id=museum_id, exhibit_id=item.id, blob_key=original_key, preview_blob_key=preview_key, mime=image.content_type, source_label="Original object photograph", byte_size=len(raw), checksum=sha256(raw).hexdigest()))
            session.add(CaptureRequest(user_id=user.id, request_key=request_key, museum_id=museum_id, exhibit_id=item.id, fingerprint=fingerprint))
            session.commit()
        except Exception:
            session.rollback()
            cleanup_failed = False
            for key in stored_keys:
                try:
                    store.delete(key)
                except MediaUnavailable:
                    cleanup_failed = True
            if cleanup_failed:
                raise MediaUnavailable("The image was not saved to an exhibit. Private storage cleanup needs an administrator retry.")
            raise MediaUnavailable("The object could not be saved. Your form is unchanged; please try again.")
        return serialize_exhibit(session, item)

    @app.get("/api/v1/assets/{asset_id}/content")
    def image_content(asset_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        asset = session.get(Asset, asset_id)
        if not asset or not asset.preview_blob_key:
            raise HTTPException(404, "This private resource is unavailable.")
        member = membership(session, asset.museum_id, user.id)
        item = session.get(Exhibit, asset.exhibit_id)
        if not item or item.museum_id != asset.museum_id or (member.role != "curator" and (item.status != "published" or asset.kind == "support")):
            raise HTTPException(404, "This private resource is unavailable.")
        return Response(storage().get(asset.preview_blob_key), media_type="image/jpeg", headers={"Content-Disposition": 'inline; filename="object-preview.jpg"'})

    app.state.get_storage = storage
    register_evidence_routes(app, db, actor, mutation, membership, storage)
    register_interview_routes(app, db, actor, mutation, membership, storage, session_secret, origin)
    register_story_routes(app, db, actor, mutation, membership, storage, session_secret, origin)
    register_graph_routes(app, db, actor, membership)
    register_viewer_routes(app, db, actor, mutation, membership, session_secret, origin)
    register_demo_routes(app, db, mutation, storage)
    return app
