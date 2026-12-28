"""TH-12: distinct, one-use viewer enrollment capabilities."""
from alembic import op
import sqlalchemy as s
revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("viewer_invitations",
        s.Column("id", s.String(36), primary_key=True),
        s.Column("museum_id", s.String(36), s.ForeignKey("museums.id"), nullable=False),
        s.Column("token_hash", s.String(64), nullable=False, unique=True),
        s.Column("expires_at", s.DateTime(timezone=True), nullable=False),
        s.Column("revoked_at", s.DateTime(timezone=True)),
        s.Column("redeemed_by", s.String(36), s.ForeignKey("users.id")),
        s.Column("redeemed_at", s.DateTime(timezone=True)),
        s.Column("created_at", s.DateTime(timezone=True), nullable=False))
    op.create_index("ix_viewer_invitations_museum_id", "viewer_invitations", ["museum_id"])


def downgrade():
    op.drop_table("viewer_invitations")
