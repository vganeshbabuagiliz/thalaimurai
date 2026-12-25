from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import postgresql
from app.models import Base


def test_migration_upgrade_and_downgrade(tmp_path, monkeypatch):
    url = "sqlite:///" + str(tmp_path / "migration.db")
    monkeypatch.setenv("DATABASE_URL", url)
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    command.upgrade(config, "head")
    engine = create_engine(url)
    assert set(Base.metadata.tables).issubset(inspect(engine).get_table_names())
    engine.dispose()
    command.downgrade(config, "base")
    engine = create_engine(url)
    assert not set(Base.metadata.tables).intersection(inspect(engine).get_table_names())
    engine.dispose()


def test_postgresql_schema_compilation():
    # Compilation only, not a PostgreSQL connection or an AGE smoke test.
    ddl = "\n".join(str(CreateTable(table).compile(dialect=postgresql.dialect())) for table in Base.metadata.sorted_tables)
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "FOREIGN KEY(museum_id, exhibit_id) REFERENCES exhibits" in ddl


def test_existing_cover_backfilled_before_supporting_evidence(tmp_path, monkeypatch):
    from sqlalchemy import text
    url = "sqlite:///" + str(tmp_path / "backfill.db")
    monkeypatch.setenv("DATABASE_URL", url)
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    command.upgrade(config, "0003")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO users (id,issuer,subject,display_name) VALUES ('u','synthetic','one','Test')"))
        connection.execute(text("INSERT INTO museums (id,owner_id,title) VALUES ('m','u','Synthetic')"))
        connection.execute(text("INSERT INTO exhibits (id,museum_id,title,context,status,created_at) VALUES ('e','m','Test','Synthetic','draft',CURRENT_TIMESTAMP)"))
        connection.execute(text("INSERT INTO assets (id,museum_id,exhibit_id,blob_key,mime,source_label,preview_blob_key) VALUES ('a','m','e','synthetic-original','image/jpeg','Original object photograph','synthetic-preview')"))
    engine.dispose()
    command.upgrade(config, "head")
    engine = create_engine(url)
    with engine.connect() as connection:
        row = connection.execute(text("SELECT kind,preview_blob_key,created_at FROM assets WHERE id='a'")).one()
        assert row[0] == "cover" and row[1] == "synthetic-preview" and row[2] is not None
    engine.dispose()
