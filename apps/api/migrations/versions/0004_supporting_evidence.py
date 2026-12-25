"""TH-03: distinguish source-labeled evidence from exhibit covers."""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    # The default backfills all pre-TH-03 images as covers.
    # Batch mode handles SQLite's non-constant timestamp default when testing
    # upgrades with existing rows; PostgreSQL emits normal ALTER TABLE DDL.
    with op.batch_alter_table("assets") as batch:
        batch.add_column(sa.Column("kind", sa.String(20), nullable=False, server_default="cover"))
        batch.add_column(sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("uq_assets_scope_id", "assets", ["museum_id", "exhibit_id", "id"], unique=True)
    op.create_table("evidence_requests", sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), primary_key=True), sa.Column("request_key", sa.String(36), primary_key=True), sa.Column("museum_id", sa.String(36), nullable=False), sa.Column("exhibit_id", sa.String(36), nullable=False), sa.Column("asset_id", sa.String(36), nullable=False), sa.Column("fingerprint", sa.String(64), nullable=False), sa.ForeignKeyConstraint(["museum_id", "exhibit_id", "asset_id"], ["assets.museum_id", "assets.exhibit_id", "assets.id"]))


def downgrade():
    op.drop_table("evidence_requests")
    op.drop_index("uq_assets_scope_id", table_name="assets")
    op.drop_column("assets", "created_at")
    op.drop_column("assets", "kind")
