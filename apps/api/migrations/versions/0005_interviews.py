"""TH-04–07: private questions, scoped interviews, original sources and durable jobs."""
from alembic import op
import sqlalchemy as s
revision="0005"
down_revision="0004"
branch_labels=None
depends_on=None

def ident(): return s.Column("id",s.String(36),primary_key=True)
def scope(): return [s.Column("museum_id",s.String(36),nullable=False),s.Column("exhibit_id",s.String(36),nullable=False)]
def exhibit_fk(): return s.ForeignKeyConstraint(["museum_id","exhibit_id"],["exhibits.museum_id","exhibits.id"])
def contribution_fk(): return s.ForeignKeyConstraint(["museum_id","exhibit_id","contribution_id"],["contributions.museum_id","contributions.exhibit_id","contributions.id"])

def upgrade():
 op.add_column("exhibits",s.Column("evidence_revision",s.Integer(),nullable=False,server_default="0"))
 op.create_table("interview_questions",ident(),*scope(),s.Column("text_en",s.Text(),nullable=False),s.Column("text_ta",s.Text(),nullable=False),s.Column("active",s.Boolean(),nullable=False),s.Column("revision",s.Integer(),nullable=False),s.Column("model",s.String(80),nullable=False),s.Column("generation_key",s.String(36),nullable=False),exhibit_fk(),s.UniqueConstraint("museum_id","exhibit_id","id"))
 op.create_table("invitations",ident(),*scope(),s.Column("question_id",s.String(36),nullable=False),s.Column("token_hash",s.String(64),nullable=False,unique=True),s.Column("recipient_label",s.String(120),nullable=False),s.Column("question_en",s.Text(),nullable=False),s.Column("question_ta",s.Text(),nullable=False),s.Column("expires_at",s.DateTime(timezone=True),nullable=False),s.Column("revoked_at",s.DateTime(timezone=True)),s.Column("finalized_at",s.DateTime(timezone=True)),s.Column("created_at",s.DateTime(timezone=True),nullable=False),s.ForeignKeyConstraint(["museum_id","exhibit_id","question_id"],["interview_questions.museum_id","interview_questions.exhibit_id","interview_questions.id"]),s.UniqueConstraint("museum_id","exhibit_id","id"))
 op.create_table("contributions",ident(),*scope(),s.Column("invite_id",s.String(36),nullable=False,unique=True),s.Column("claim_hash",s.String(64),nullable=False),s.Column("language",s.String(10),nullable=False),s.Column("state",s.String(30),nullable=False),s.Column("consent_at",s.DateTime(timezone=True),nullable=False),s.Column("consent_version",s.String(40),nullable=False),s.Column("original_asset_id",s.String(36)),s.Column("prompt_asset_id",s.String(36)),s.Column("normalized_blob_key",s.String(500)),s.Column("duration_ms",s.Integer()),s.Column("submitted_at",s.DateTime(timezone=True)),s.Column("deleted_at",s.DateTime(timezone=True)),s.ForeignKeyConstraint(["museum_id","exhibit_id","invite_id"],["invitations.museum_id","invitations.exhibit_id","invitations.id"]),s.ForeignKeyConstraint(["museum_id","exhibit_id","original_asset_id"],["assets.museum_id","assets.exhibit_id","assets.id"]),s.ForeignKeyConstraint(["museum_id","exhibit_id","prompt_asset_id"],["assets.museum_id","assets.exhibit_id","assets.id"]),s.UniqueConstraint("museum_id","exhibit_id","id"))
 op.create_table("transcript_versions",ident(),*scope(),s.Column("contribution_id",s.String(36),nullable=False),s.Column("kind",s.String(30),nullable=False),s.Column("text",s.Text(),nullable=False),s.Column("model",s.String(80),nullable=False),s.Column("accepted",s.Boolean(),nullable=False),s.Column("created_at",s.DateTime(timezone=True),nullable=False),contribution_fk())
 op.create_table("processing_jobs",ident(),*scope(),s.Column("contribution_id",s.String(36)),s.Column("kind",s.String(30),nullable=False),s.Column("request_key",s.String(160),nullable=False),s.Column("status",s.String(20),nullable=False),s.Column("attempts",s.Integer(),nullable=False),s.Column("payload",s.JSON(),nullable=False),s.Column("provider_job_id",s.String(160)),s.Column("lease_until",s.DateTime(timezone=True)),s.Column("error_code",s.String(60)),s.Column("created_at",s.DateTime(timezone=True),nullable=False),exhibit_fk(),contribution_fk(),s.UniqueConstraint("museum_id","kind","request_key"))
 op.create_table("removal_receipts",ident(),*scope(),s.Column("contribution_id",s.String(36),nullable=False,unique=True),s.Column("token_hash",s.String(64),nullable=False,unique=True),contribution_fk())
 for table,column in [("interview_questions","museum_id"),("invitations","museum_id"),("contributions","museum_id"),("transcript_versions","contribution_id"),("processing_jobs","museum_id"),("processing_jobs","status")]: op.create_index(f"ix_{table}_{column}",table,[column])

def downgrade():
 for table in ["removal_receipts","processing_jobs","transcript_versions","contributions","invitations","interview_questions"]: op.drop_table(table)
 op.drop_column("exhibits","evidence_revision")
