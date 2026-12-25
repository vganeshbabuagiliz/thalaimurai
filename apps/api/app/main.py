import os
import secrets
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from authlib.integrations.starlette_client import OAuth
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

from .models import AuthSession, Exhibit, Membership, Museum, User

load_dotenv()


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


def create_app(database_url=None, session_secret=None, public_origin=None):
    database_url = database_url or os.environ.get("DATABASE_URL")
    session_secret = session_secret or os.environ.get("SESSION_SECRET", "")
    origin = (public_origin or os.environ.get("PUBLIC_ORIGIN", "http://localhost:3000")).rstrip("/")
    if not database_url or len(session_secret) < 32 or session_secret.startswith("replace-"):
        raise RuntimeError("Configure DATABASE_URL and a random SESSION_SECRET of at least 32 characters")
    parsed = urlparse(origin)
    if parsed.scheme != "https" and parsed.hostname not in ("localhost", "127.0.0.1"):
        raise RuntimeError("PUBLIC_ORIGIN must use HTTPS outside loopback development")
    engine = create_engine(database_url, pool_pre_ping=True)
    sessions = sessionmaker(engine, expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(app):
        yield
        engine.dispose()

    app = FastAPI(title="Thalaimurai", lifespan=lifespan)
    app.state.engine = engine
    app.state.sessions = sessions
    app.add_middleware(SessionMiddleware, secret_key=session_secret, session_cookie="thalaimurai_session", https_only=parsed.scheme == "https", same_site="lax", max_age=3600)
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
        if not user:
            raise HTTPException(401, "Sign in to access your private museum.")
        return user

    app.state.actor_dependency = actor

    def mutation(request: Request):
        expected = request.session.get("csrf")
        supplied = request.headers.get("X-CSRF-Token", "")
        if request.headers.get("origin") != origin or not expected or not secrets.compare_digest(expected, supplied):
            raise HTTPException(403, "Refresh this page and try again.")

    def membership(session, museum_id, user_id, curator=False):
        member = session.get(Membership, (museum_id, user_id))
        if not member or member.status != "active" or (curator and member.role != "curator"):
            raise HTTPException(404, "This private resource is unavailable.")
        return member

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/v1/auth/login")
    async def login(request: Request):
        if not discovery:
            raise HTTPException(503, "Sign-in is not configured yet.")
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
        old_id = request.session.get("auth_id", "")
        old = session.get(AuthSession, sha256(old_id.encode()).hexdigest()) if old_id else None
        if old:
            session.delete(old)
        raw_id = secrets.token_urlsafe(32)
        session.add(AuthSession(id=sha256(raw_id.encode()).hexdigest(), user_id=user.id, expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
        session.commit()
        request.session.clear()
        request.session.update(auth_id=raw_id, csrf=secrets.token_urlsafe(32))
        return RedirectResponse("/")

    @app.get("/api/v1/me")
    def me(request: Request, user: User = Depends(actor)):
        if "csrf" not in request.session:
            request.session["csrf"] = secrets.token_urlsafe(32)
        return {"id": user.id, "display_name": user.display_name, "csrf_token": request.session["csrf"]}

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
        return session.scalars(query.order_by(Exhibit.created_at.desc())).all()

    @app.post("/api/v1/museums/{museum_id}/exhibits", status_code=201, response_model=ExhibitOutput, dependencies=[Depends(mutation)])
    def create_exhibit(museum_id: str, data: ExhibitInput, user: User = Depends(actor), session: Session = Depends(db)):
        membership(session, museum_id, user.id, curator=True)
        if not data.identity_confirmed:
            raise HTTPException(422, "Confirm the object's identity before saving.")
        exhibit = Exhibit(museum_id=museum_id, title=data.title, context=data.context)
        session.add(exhibit)
        session.commit()
        return exhibit

    @app.get("/api/v1/exhibits/{exhibit_id}", response_model=ExhibitOutput)
    def exhibit(exhibit_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        item = session.get(Exhibit, exhibit_id)
        if not item:
            raise HTTPException(404, "This private resource is unavailable.")
        member = membership(session, item.museum_id, user.id)
        if member.role != "curator" and item.status != "published":
            raise HTTPException(404, "This private resource is unavailable.")
        return item

    return app
