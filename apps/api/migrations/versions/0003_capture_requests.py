"""TH-02: idempotent capture retries."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("capture_requests", sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True), sa.Column("request_key", sa.String(36), primary_key=True), sa.Column("museum_id", sa.String(36), nullable=False), sa.Column("exhibit_id", sa.String(36), nullable=False), sa.Column("fingerprint", sa.String(64), nullable=False), sa.ForeignKeyConstraint(["museum_id", "exhibit_id"], ["exhibits.museum_id", "exhibits.id"]))


def downgrade():
    op.drop_table("capture_requests")
