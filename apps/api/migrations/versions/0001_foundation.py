"""TH-01 TH-02: private museum and exhibit foundation."""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("users", sa.Column("id", sa.String(36), primary_key=True), sa.Column("issuer", sa.String(500), nullable=False), sa.Column("subject", sa.String(500), nullable=False), sa.Column("display_name", sa.String(120), nullable=False), sa.UniqueConstraint("issuer", "subject"))
    op.create_table("auth_sessions", sa.Column("id", sa.String(64), primary_key=True), sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False), sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("museums", sa.Column("id", sa.String(36), primary_key=True), sa.Column("owner_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False), sa.Column("title", sa.String(120), nullable=False))
    op.create_table("memberships", sa.Column("museum_id", sa.String(36), sa.ForeignKey("museums.id"), primary_key=True), sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True), sa.Column("role", sa.String(20), nullable=False), sa.Column("status", sa.String(20), nullable=False))
    op.create_table("exhibits", sa.Column("id", sa.String(36), primary_key=True), sa.Column("museum_id", sa.String(36), sa.ForeignKey("museums.id"), nullable=False), sa.Column("title", sa.String(160), nullable=False), sa.Column("context", sa.Text(), nullable=False), sa.Column("status", sa.String(20), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False), sa.UniqueConstraint("museum_id", "id"))
    op.create_index("ix_exhibits_museum_id", "exhibits", ["museum_id"])
    op.create_table("assets", sa.Column("id", sa.String(36), primary_key=True), sa.Column("museum_id", sa.String(36), nullable=False), sa.Column("exhibit_id", sa.String(36), nullable=False), sa.Column("blob_key", sa.String(500), nullable=False, unique=True), sa.Column("mime", sa.String(100), nullable=False), sa.Column("source_label", sa.String(160), nullable=False), sa.ForeignKeyConstraint(["museum_id", "exhibit_id"], ["exhibits.museum_id", "exhibits.id"]))
    op.create_index("ix_assets_museum_id", "assets", ["museum_id"])


def downgrade():
    for table in ("assets", "exhibits", "memberships", "museums", "auth_sessions", "users"):
        op.drop_table(table)
