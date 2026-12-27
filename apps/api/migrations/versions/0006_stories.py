"""TH-08–11: source-linked claims and curator-approved stories."""
from alembic import op
import sqlalchemy as s
revision="0006"
down_revision="0005"
branch_labels=None
depends_on=None

def scope(): return [s.Column("id",s.String(36),primary_key=True),s.Column("museum_id",s.String(36),nullable=False),s.Column("exhibit_id",s.String(36),nullable=False)]

def upgrade():
 op.create_table("stories",*scope(),s.Column("status",s.String(20),nullable=False),s.Column("revision",s.Integer(),nullable=False),s.Column("evidence_revision",s.Integer(),nullable=False),s.Column("blocks",s.JSON(),nullable=False),s.Column("quest",s.JSON()),s.Column("source_ids",s.JSON(),nullable=False),s.Column("model",s.String(80),nullable=False),s.Column("created_at",s.DateTime(timezone=True),nullable=False),s.ForeignKeyConstraint(["museum_id","exhibit_id"],["exhibits.museum_id","exhibits.id"]),s.UniqueConstraint("museum_id","exhibit_id","id"))
 op.create_table("claims",*scope(),s.Column("story_id",s.String(36),nullable=False),s.Column("subject",s.String(160),nullable=False),s.Column("predicate",s.String(80),nullable=False),s.Column("value",s.String(300),nullable=False),s.Column("status",s.String(20),nullable=False),s.Column("conflict_group",s.String(80)),s.ForeignKeyConstraint(["museum_id","exhibit_id","story_id"],["stories.museum_id","stories.exhibit_id","stories.id"]),s.UniqueConstraint("museum_id","exhibit_id","id"))
 op.create_table("claim_sources",*scope(),s.Column("claim_id",s.String(36),nullable=False),s.Column("contribution_id",s.String(36)),s.Column("excerpt",s.Text(),nullable=False),s.ForeignKeyConstraint(["museum_id","exhibit_id","claim_id"],["claims.museum_id","claims.exhibit_id","claims.id"]),s.ForeignKeyConstraint(["museum_id","exhibit_id","contribution_id"],["contributions.museum_id","contributions.exhibit_id","contributions.id"]))
 for table,column in [("stories","exhibit_id"),("claims","story_id"),("claim_sources","claim_id")]: op.create_index(f"ix_{table}_{column}",table,[column])

def downgrade():
 for table in ["claim_sources","claims","stories"]: op.drop_table(table)
