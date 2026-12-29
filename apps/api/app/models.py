from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import Boolean, JSON, Index, DateTime, ForeignKey, ForeignKeyConstraint, String, Text, UniqueConstraint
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


class EmailChallenge(Base):
    __tablename__ = "email_challenges"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(254))
    code_hash: Mapped[str] = mapped_column(String(64))
    browser_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(default=0)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False)


class EmailRate(Base):
    __tablename__ = "email_rates"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    count: Mapped[int] = mapped_column(default=0)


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


class DemoRelease(Base):
    __tablename__ = "demo_releases"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    museum_id: Mapped[str] = mapped_column(ForeignKey("museums.id"), unique=True)
    epoch: Mapped[str] = mapped_column(String(64))
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    media: Mapped[dict] = mapped_column(JSON)


class ViewerInvitation(Base):
    __tablename__ = "viewer_invitations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(ForeignKey("museums.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    redeemed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Exhibit(Base):
    __tablename__ = "exhibits"
    __table_args__ = (UniqueConstraint("museum_id", "id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(ForeignKey("museums.id"), index=True)
    title: Mapped[str] = mapped_column(String(160))
    context: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    evidence_revision: Mapped[int] = mapped_column(default=0, server_default="0")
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


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id"], ["exhibits.museum_id", "exhibits.id"]), UniqueConstraint("museum_id", "exhibit_id", "id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36), index=True)
    exhibit_id: Mapped[str] = mapped_column(String(36))
    text_en: Mapped[str] = mapped_column(Text)
    text_ta: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    revision: Mapped[int] = mapped_column(default=1)
    model: Mapped[str] = mapped_column(String(80))
    generation_key: Mapped[str] = mapped_column(String(36))


class Invitation(Base):
    __tablename__ = "invitations"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id", "question_id"], ["interview_questions.museum_id", "interview_questions.exhibit_id", "interview_questions.id"]), UniqueConstraint("museum_id", "exhibit_id", "id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36), index=True)
    exhibit_id: Mapped[str] = mapped_column(String(36))
    question_id: Mapped[str] = mapped_column(String(36))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    recipient_label: Mapped[str] = mapped_column(String(120), default="")
    question_en: Mapped[str] = mapped_column(Text)
    question_ta: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Contribution(Base):
    __tablename__ = "contributions"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id", "invite_id"], ["invitations.museum_id", "invitations.exhibit_id", "invitations.id"]), ForeignKeyConstraint(["museum_id", "exhibit_id", "original_asset_id"], ["assets.museum_id", "assets.exhibit_id", "assets.id"]), ForeignKeyConstraint(["museum_id", "exhibit_id", "prompt_asset_id"], ["assets.museum_id", "assets.exhibit_id", "assets.id"]), UniqueConstraint("invite_id"), UniqueConstraint("museum_id", "exhibit_id", "id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36), index=True)
    exhibit_id: Mapped[str] = mapped_column(String(36))
    invite_id: Mapped[str] = mapped_column(String(36))
    claim_hash: Mapped[str] = mapped_column(String(64))
    language: Mapped[str] = mapped_column(String(10))
    state: Mapped[str] = mapped_column(String(30), default="draft")
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consent_version: Mapped[str] = mapped_column(String(40))
    original_asset_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    prompt_asset_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    normalized_blob_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TranscriptVersion(Base):
    __tablename__ = "transcript_versions"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id", "contribution_id"], ["contributions.museum_id", "contributions.exhibit_id", "contributions.id"]),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36))
    exhibit_id: Mapped[str] = mapped_column(String(36))
    contribution_id: Mapped[str] = mapped_column(String(36), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    text: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(80))
    accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id"], ["exhibits.museum_id", "exhibits.id"]), ForeignKeyConstraint(["museum_id", "exhibit_id", "contribution_id"], ["contributions.museum_id", "contributions.exhibit_id", "contributions.id"]), UniqueConstraint("museum_id", "kind", "request_key"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36), index=True)
    exhibit_id: Mapped[str] = mapped_column(String(36))
    contribution_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    kind: Mapped[str] = mapped_column(String(30))
    request_key: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    attempts: Mapped[int] = mapped_column(default=0)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    provider_job_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class RemovalReceipt(Base):
    __tablename__ = "removal_receipts"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id", "contribution_id"], ["contributions.museum_id", "contributions.exhibit_id", "contributions.id"]),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36))
    exhibit_id: Mapped[str] = mapped_column(String(36))
    contribution_id: Mapped[str] = mapped_column(String(36), unique=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)


class Story(Base):
    __tablename__ = "stories"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id"], ["exhibits.museum_id", "exhibits.id"]), UniqueConstraint("museum_id", "exhibit_id", "id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36))
    exhibit_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    revision: Mapped[int] = mapped_column(default=1)
    evidence_revision: Mapped[int] = mapped_column()
    blocks: Mapped[list] = mapped_column(JSON)
    quest: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source_ids: Mapped[list] = mapped_column(JSON)
    model: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id", "story_id"], ["stories.museum_id", "stories.exhibit_id", "stories.id"]), UniqueConstraint("museum_id", "exhibit_id", "id"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36))
    exhibit_id: Mapped[str] = mapped_column(String(36))
    story_id: Mapped[str] = mapped_column(String(36), index=True)
    subject: Mapped[str] = mapped_column(String(160))
    predicate: Mapped[str] = mapped_column(String(80))
    value: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20))
    conflict_group: Mapped[str | None] = mapped_column(String(80), nullable=True)


class ClaimSource(Base):
    __tablename__ = "claim_sources"
    __table_args__ = (ForeignKeyConstraint(["museum_id", "exhibit_id", "claim_id"], ["claims.museum_id", "claims.exhibit_id", "claims.id"]), ForeignKeyConstraint(["museum_id", "exhibit_id", "contribution_id"], ["contributions.museum_id", "contributions.exhibit_id", "contributions.id"]))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    museum_id: Mapped[str] = mapped_column(String(36))
    exhibit_id: Mapped[str] = mapped_column(String(36))
    claim_id: Mapped[str] = mapped_column(String(36), index=True)
    contribution_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    excerpt: Mapped[str] = mapped_column(Text)
