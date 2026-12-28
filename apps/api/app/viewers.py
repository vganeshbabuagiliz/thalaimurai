"""TH-12: one-use viewer enrollment and a stable, credential-free QR URL."""
from datetime import timedelta
from io import BytesIO
import secrets
from urllib.parse import quote

from fastapi import Depends, HTTPException, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .interviews import TokenInput, aware, now, token_hash
from .models import Exhibit, Membership, User, ViewerInvitation, new_id


def active(inv):
    return inv and not inv.revoked_at and aware(inv.expires_at) > now()


def invitation_json(inv):
    return {"id": inv.id, "expires_at": inv.expires_at.isoformat(),
        "status": "revoked" if inv.revoked_at else "redeemed" if inv.redeemed_by else "active" if active(inv) else "expired"}


def exhibit_url(origin, item):
    return origin + "/?museum=" + quote(item.museum_id, safe="") + "&exhibit=" + quote(item.id, safe="")


def register_viewer_routes(app, db, actor, mutation, membership, secret, origin):
    @app.post("/api/v1/museums/{museum_id}/viewer-invitations", status_code=201, dependencies=[Depends(mutation)])
    def invite(museum_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        membership(session, museum_id, user.id, curator=True)
        token = secrets.token_urlsafe(32)
        inv = ViewerInvitation(id=new_id(), museum_id=museum_id, token_hash=token_hash(secret, token, "viewer"), expires_at=now() + timedelta(days=7))
        session.add(inv)
        session.commit()
        return {**invitation_json(inv), "url": origin + "/join#token=" + token}

    @app.get("/api/v1/museums/{museum_id}/viewer-invitations")
    def invitations(museum_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        membership(session, museum_id, user.id, curator=True)
        return [invitation_json(i) for i in session.scalars(select(ViewerInvitation).where(ViewerInvitation.museum_id == museum_id).order_by(ViewerInvitation.created_at.desc())).all()]

    @app.delete("/api/v1/viewer-invitations/{invite_id}", dependencies=[Depends(mutation)])
    def revoke_invitation(invite_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        inv = session.get(ViewerInvitation, invite_id, with_for_update=True)
        if not inv:
            raise HTTPException(404, "This private resource is unavailable.")
        membership(session, inv.museum_id, user.id, curator=True)
        inv.revoked_at = now()
        session.commit()
        return {"revoked": True}

    @app.post("/api/v1/viewer-invitations/exchange", dependencies=[Depends(mutation)])
    def exchange(request: Request, data: TokenInput, session: Session = Depends(db)):
        request.session.pop("viewer_invite", None)
        inv = session.scalar(select(ViewerInvitation).where(ViewerInvitation.token_hash == token_hash(secret, data.token, "viewer")))
        if not active(inv) or inv.redeemed_by:
            raise HTTPException(404, "This viewer invitation is unavailable. Ask the curator for a new link.")
        request.session["viewer_invite"] = inv.id
        return {"ready": True}

    @app.get("/api/v1/viewer-enrollment")
    def enrollment(request: Request, session: Session = Depends(db)):
        inv = session.get(ViewerInvitation, request.session.get("viewer_invite", ""))
        if not active(inv):
            raise HTTPException(404, "This viewer invitation is unavailable. Ask the curator for a new link.")
        # No museum metadata is exposed before authenticated, explicit enrollment.
        return {"ready": True}

    @app.post("/api/v1/viewer-enrollment", dependencies=[Depends(mutation)])
    def redeem(request: Request, user: User = Depends(actor), session: Session = Depends(db)):
        inv = session.get(ViewerInvitation, request.session.get("viewer_invite", ""), with_for_update=True)
        if not active(inv) or (inv.redeemed_by and inv.redeemed_by != user.id):
            raise HTTPException(404, "This viewer invitation is unavailable. Ask the curator for a new link.")
        member = session.get(Membership, (inv.museum_id, user.id), with_for_update=True)
        if inv.redeemed_by and (not member or member.status != "active"):
            raise HTTPException(404, "This viewer invitation is unavailable. Ask the curator for a new link.")
        if not member:
            member = Membership(museum_id=inv.museum_id, user_id=user.id, role="viewer")
            session.add(member)
        elif not inv.redeemed_by:
            member.status = "active"
        # Existing curators keep their role. A capability never grants curator privileges.
        inv.redeemed_by = user.id
        inv.redeemed_at = inv.redeemed_at or now()
        session.commit()
        return {"museum_id": inv.museum_id, "url": "/?museum=" + quote(inv.museum_id, safe="")}

    @app.get("/api/v1/museums/{museum_id}/viewers")
    def viewers(museum_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        membership(session, museum_id, user.id, curator=True)
        rows = session.execute(select(User, Membership.status).join(Membership, Membership.user_id == User.id).where(Membership.museum_id == museum_id, Membership.role == "viewer")).all()
        return [{"id": u.id, "display_name": u.display_name, "status": status} for u, status in rows]

    @app.delete("/api/v1/museums/{museum_id}/viewers/{user_id}", dependencies=[Depends(mutation)])
    def revoke_viewer(museum_id: str, user_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        membership(session, museum_id, user.id, curator=True)
        member = session.get(Membership, (museum_id, user_id), with_for_update=True)
        if not member or member.role != "viewer":
            raise HTTPException(404, "This private resource is unavailable.")
        member.status = "revoked"
        session.commit()
        return {"revoked": True}

    def qr_item(session, exhibit_id, user):
        item = session.get(Exhibit, exhibit_id)
        if not item:
            raise HTTPException(404, "This private resource is unavailable.")
        membership(session, item.museum_id, user.id, curator=True)
        return item

    @app.get("/api/v1/exhibits/{exhibit_id}/qr")
    def qr_link(exhibit_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        item = qr_item(session, exhibit_id, user)
        return {"url": exhibit_url(origin, item), "image_url": f"/api/v1/exhibits/{item.id}/qr.png"}

    @app.get("/api/v1/exhibits/{exhibit_id}/qr.png")
    def qr_image(exhibit_id: str, user: User = Depends(actor), session: Session = Depends(db)):
        import qrcode
        item = qr_item(session, exhibit_id, user)
        image = qrcode.make(exhibit_url(origin, item), box_size=8, border=4)
        data = BytesIO()
        image.save(data, format="PNG")
        return Response(data.getvalue(), media_type="image/png", headers={"Content-Disposition": 'inline; filename="exhibit-qr.png"'})
