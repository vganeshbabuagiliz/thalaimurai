# Build from the repository root: docker build -f apps/api/Dockerfile .
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production \
    DEV_AUTH_ENABLED=0 \
    AGE_ENABLED=1

WORKDIR /app/apps/api

COPY apps/api/requirements.lock.txt ./requirements.lock.txt
# PyAV/psycopg use published wheels; no compiler/toolchain in the runtime image.
RUN python -m pip install --no-cache-dir --only-binary=av,psycopg-binary -r requirements.lock.txt \
    && groupadd --gid 10001 thalaimurai \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin thalaimurai

COPY apps/api/app ./app
COPY apps/api/migrations ./migrations
COPY apps/api/alembic.ini apps/api/docker_entrypoint.py ./
COPY tools/seed_demo.py /app/tools/seed_demo.py

USER 10001:10001
EXPOSE 8000

ENTRYPOINT ["python", "docker_entrypoint.py"]
CMD ["python", "-m", "uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
