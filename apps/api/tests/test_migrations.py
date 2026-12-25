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
