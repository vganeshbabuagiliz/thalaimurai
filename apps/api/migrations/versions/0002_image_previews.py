"""TH-02: preserved originals and private display previews."""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assets", sa.Column("preview_blob_key", sa.String(500), nullable=True))
    op.add_column("assets", sa.Column("byte_size", sa.Integer(), nullable=True))
    op.add_column("assets", sa.Column("checksum", sa.String(64), nullable=True))


def downgrade():
    for name in ("checksum", "byte_size", "preview_blob_key"):
        op.drop_column("assets", name)
