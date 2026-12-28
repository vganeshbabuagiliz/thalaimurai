"""TH-01/11/13: explicitly provisioned fictional guest showcase."""
from alembic import op
import sqlalchemy as s
revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("demo_releases",
        s.Column("id", s.String(40), primary_key=True),
        s.Column("museum_id", s.String(36), s.ForeignKey("museums.id"), nullable=False, unique=True),
        s.Column("epoch", s.String(64), nullable=False),
        s.Column("active", s.Boolean(), nullable=False),
        s.Column("media", s.JSON(), nullable=False))


def downgrade():
    op.drop_table("demo_releases")
