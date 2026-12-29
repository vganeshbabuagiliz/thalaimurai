"""Docker-only bootstrap: load vault secrets before uvicorn, Alembic or seeding."""
from app.container_startup import main


if __name__ == "__main__":
    raise SystemExit(main())
