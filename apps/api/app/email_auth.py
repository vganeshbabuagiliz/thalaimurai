"""TH-01: browser-bound single-use email codes; no code/message logging."""
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hmac
import os
import re
import secrets
import smtplib
import ssl

from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, text

from .models import EmailChallenge, EmailRate, User, ViewerInvitation

ISSUER = "urn:thalaimurai:email"
FAILURE = "The code is invalid or expired. Request a new code and try again."


def enabled():
    return os.environ.get("EMAIL_OTP_ENABLED") == "1"


def can_create_museum(email):
    allowed = {e.strip().lower() for e in os.environ.get("MUSEUM_CREATOR_EMAILS", "").split(",") if e.strip()}
    if email.lower() in allowed:
        return True
    try:
        until = datetime.fromisoformat(os.environ.get("MUSEUM_OPEN_SIGNUP_UNTIL", "").replace("Z", "+00:00"))
        return until.utcoffset() is not None and datetime.now(timezone.utc) < until
    except (ValueError, TypeError):
        return False


def normalize_email(value):
    value = value.strip().lower()
    if len(value) > 254 or not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,63}", value):
        raise HTTPException(422, "Enter a valid email address.")
    return value


def aware(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def smtp_send(email, code):
    message = EmailMessage()
    message["From"] = os.environ["SMTP_FROM"]
    message["To"] = email
    message["Subject"] = "Your Thalaimurai sign-in code"
    message.set_content(f"Your Thalaimurai sign-in code is {code}.\n\nIt expires in 5 minutes and can be used once. If you did not request it, ignore this message.")
    with smtplib.SMTP(os.environ["SMTP_HOST"], 587, timeout=15) as server:
        server.ehlo()
        server.starttls(context=ssl.create_default_context())
        server.ehlo()
        server.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
        server.send_message(message)


class StartInput(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    next: str = Field(default="/", max_length=300)


class VerifyInput(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


def register_email_auth(app, db, mutation, start_session, safe_return, secret):
    def digest(purpose, value):
        return hmac.new(secret.encode(), (purpose + ":" + value).encode(), "sha256").hexdigest()

    def lock(session):
        if session.bind.dialect.name == "postgresql":
            session.execute(text("SELECT pg_advisory_xact_lock(714039126)"))

    def throttle(session, email, ip, now):
        for kind, value, limit in (("email", email, 5), ("ip", ip, 100), ("global", "all", 200)):
            key = digest("rate-" + kind, value)
            row = session.get(EmailRate, key)
            if not row:
                row = EmailRate(id=key, started_at=now, count=0)
                session.add(row)
            elif aware(row.started_at) + timedelta(hours=1) <= now:
                row.started_at, row.count = now, 0
            if row.count >= limit:
                session.commit()
                raise HTTPException(429, "Too many code requests. Try again later.")
            row.count += 1

    @app.post("/api/v1/auth/email/start", dependencies=[Depends(mutation)])
    def start(data: StartInput, request: Request, session=Depends(db)):
        if not enabled():
            raise HTTPException(404, "Sign-in is unavailable.")
        email = normalize_email(data.email)
        now = datetime.now(timezone.utc)
        key = digest("email", email)
        lock(session)
        session.execute(delete(EmailChallenge).where(EmailChallenge.created_at < now - timedelta(days=1)))
        session.execute(delete(EmailRate).where(EmailRate.started_at < now - timedelta(hours=2)))
        row = session.get(EmailChallenge, key)
        if row and aware(row.created_at) + timedelta(seconds=60) > now:
            raise HTTPException(429, "Wait a minute before requesting another code.")
        throttle(session, email, request.client.host if request.client else "unknown", now)
        code = f"{secrets.randbelow(1000000):06d}"
        browser = secrets.token_urlsafe(32)
        if not row:
            row = EmailChallenge(id=key)
            session.add(row)
        row.email, row.code_hash = email, digest("code", browser + ":" + code)
        row.browser_hash = digest("browser", browser)
        row.created_at, row.expires_at = now, now + timedelta(minutes=5)
        row.attempts, row.consumed, row.delivered = 0, False, False
        session.commit()
        request.session["email_challenge"] = key
        request.session["email_browser"] = browser
        request.session["email_return"] = safe_return(data.next)
        try:
            app.state.send_login_code(email, code)
        except Exception:
            # Never include SMTP/provider exception text, addresses or codes.
            raise HTTPException(503, "Email could not be sent. Wait a minute and request another code.") from None
        lock(session)
        row = session.get(EmailChallenge, key, populate_existing=True)
        if row and hmac.compare_digest(row.browser_hash, digest("browser", browser)):
            row.delivered = True
            session.commit()
        return {"sent": True, "expires_in": 300, "retry_after": 60}

    @app.post("/api/v1/auth/email/verify", dependencies=[Depends(mutation)])
    def verify(data: VerifyInput, request: Request, session=Depends(db)):
        if not enabled():
            raise HTTPException(404, "Sign-in is unavailable.")
        lock(session)
        row = session.get(EmailChallenge, request.session.get("email_challenge", ""))
        browser = request.session.get("email_browser", "")
        now = datetime.now(timezone.utc)
        if (not row or not browser or not row.delivered or row.consumed or row.attempts >= 5
                or aware(row.expires_at) <= now or not hmac.compare_digest(row.browser_hash, digest("browser", browser))):
            raise HTTPException(401, FAILURE)
        row.attempts += 1
        if not hmac.compare_digest(row.code_hash, digest("code", browser + ":" + data.code)):
            session.commit()
            raise HTTPException(401, FAILURE)
        row.consumed = True
        row.code_hash = ""
        user = session.scalar(select(User).where(User.issuer == ISSUER, User.subject == row.email))
        if user is None:
            user = User(issuer=ISSUER, subject=row.email, display_name=row.email)
            session.add(user)
            session.flush()
        target = safe_return(request.session.get("email_return", "/"))
        start_session(request, session, user)
        pending = session.get(ViewerInvitation, request.session.get("viewer_invite", ""))
        if pending and pending.redeemed_by:
            request.session.pop("viewer_invite", None)
        return {"signed_in": True, "url": "/join" if request.session.get("viewer_invite") else target}
