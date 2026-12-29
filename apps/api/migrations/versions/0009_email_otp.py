"""TH-01: durable email challenges and send limits."""
from alembic import op
import sqlalchemy as s
revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("email_challenges", s.Column("id",s.String(64),primary_key=True),
        s.Column("email",s.String(254),nullable=False),s.Column("code_hash",s.String(64),nullable=False),
        s.Column("browser_hash",s.String(64),nullable=False),s.Column("expires_at",s.DateTime(timezone=True),nullable=False),
        s.Column("created_at",s.DateTime(timezone=True),nullable=False),s.Column("attempts",s.Integer(),nullable=False),
        s.Column("consumed",s.Boolean(),nullable=False),s.Column("delivered",s.Boolean(),nullable=False))
    op.create_table("email_rates",s.Column("id",s.String(64),primary_key=True),
        s.Column("started_at",s.DateTime(timezone=True),nullable=False),s.Column("count",s.Integer(),nullable=False))

def downgrade():
    op.drop_table("email_rates")
    op.drop_table("email_challenges")
