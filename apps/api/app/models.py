from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import Index, DateTime, ForeignKey, ForeignKeyConstraint, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("issuer", "subject"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    issuer: Mapped[str] = mapped_column(String(500))
    subject: Mapped[str] = mapped_column(String(500))
    display_name: Mapped[str] = mapped_column(String(120))


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Museum(Base):
    __tablename__ = "museums"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(120))


class Membership(Base):
    __tablename__ = "memberships"
    museum_id: Mapped[str] = mapped_column(ForeignKey("museums.id"), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="active")


class Exhibit(Base):
    __tablename__ = "exhibits"
    __table_args__ = (UniqueConstraint("museum_id", "id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(ForeignKey("museums.id"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    context: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id"], ["exhibits.museum_id", "exhibits.id"]), Index("uq_assets_scope_id", "museum_id", "exhibit_id", "id", unique=True))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36), index=True)
    exhibit_id: Mapped[str] = mapped_column(String(36))
    blob_key: Mapped[str] = mapped_column(String(500), unique=True)
    mime: Mapped[str] = mapped_column(String(100))
    source_label: Mapped[str] = mapped_column(String(160))
    preview_blob_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    byte_size: Mapped[int | None] = mapped_column(nullable=True)
    checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    kind: Mapped[str] = mapped_column(String(20), default="cover", server_default="cover")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class CaptureRequest(Base):
    __tablename__ = "capture_requests"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id"], ["exhibits.museum_id", "exhibits.id"]),)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    request_key: Mapped[str] = mapped_column(String(36), primary_key=True)
    museum_id: Mapped[str] = mapped_column(String(36))
    exhibit_id: Mapped[str] = mapped_column(String(36))
    fingerprint: Mapped[str] = mapped_column(String(64))


class EvidenceRequest(Base):
    __tablename__ = "evidence_requests"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id", "asset_id"], ["assets.museum_id", "assets.exhibit_id", "assets.id"]),)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    request_key: Mapped[str] = mapped_column(String(36), primary_key=True)
    museum_id: Mapped[str] = mapped_column(String(36))
    exhibit_id: Mapped[str] = mapped_column(String(36))
    asset_id: Mapped[str] = mapped_column(String(36))
    fingerprint: Mapped[str] = mapped_column(String(64))
