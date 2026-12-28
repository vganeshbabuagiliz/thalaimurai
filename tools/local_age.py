"""TH-11: provision only the project-local portable PostgreSQL 17 AGE cluster.

Windows bundle: ShanGor/apache-age-windows, PG17/v1.5.0-rc0 (community build).
Extract pgsql17-mingw64-x86_64-min.7z and pgsql17-dependencies.7z under .local.
Does not touch the existing PG18 cluster. Secrets stay in ignored files.
"""
from pathlib import Path
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
PG = LOCAL / "pgsql17-mingw" / "bin"
CLUSTER = LOCAL / "postgres-age"
PORT = 55440
FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def run(args, **kwargs):
    subprocess.run([str(a) for a in args], check=True, creationflags=FLAGS, **kwargs)


def main():
    os.environ["PATH"] = str(PG) + os.pathsep + str(LOCAL / "pgsql17-dependencies/bin") + os.pathsep + os.environ["PATH"]
    config_path = LOCAL / "age-services.json"
    config = json.loads(config_path.read_text()) if config_path.exists() else {"password": secrets.token_urlsafe(32)}
    config_path.write_text(json.dumps(config), encoding="utf-8")
    with socket.socket() as sock:
        listening = sock.connect_ex(("127.0.0.1", PORT)) == 0
    if not (CLUSTER / "PG_VERSION").exists():
        if listening:
            raise SystemExit("Isolated AGE port occupied; refusing to attach to another service.")
        pwfile = LOCAL / "age-password.tmp"
        pwfile.write_text(config["password"], encoding="utf-8")
        try:
            run([PG / "initdb.exe", "-D", CLUSTER, "-U", "thalaimurai_admin", "--pwfile", pwfile,
                 "--auth=scram-sha-256", "--encoding=UTF8", "--locale=C"])
        finally:
            pwfile.unlink(missing_ok=True)
    if not listening:
        run([PG / "pg_ctl.exe", "-D", CLUSTER, "-l", LOCAL / "postgres-age.log", "-o",
             f"-h 127.0.0.1 -p {PORT}", "-w", "start"])
    import psycopg
    with psycopg.connect(host="127.0.0.1", port=PORT, user="thalaimurai_admin", password=config["password"], dbname="postgres", autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname='thalaimurai_db'").fetchone():
            conn.execute("CREATE DATABASE thalaimurai_db")
    with psycopg.connect(host="127.0.0.1", port=PORT, user="thalaimurai_admin", password=config["password"], dbname="thalaimurai_db", autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS age")
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("LOAD 'age'")
        conn.execute("SET search_path=ag_catalog,public")
        versions = dict(conn.execute("SELECT extname,extversion FROM pg_extension WHERE extname IN ('age','vector')").fetchall())
        assert conn.execute("SELECT '[1,2,3]'::vector <-> '[1,2,3]'::vector").fetchone()[0] == 0
    config["database_url"] = f"postgresql+psycopg://thalaimurai_admin:{config['password']}@127.0.0.1:{PORT}/thalaimurai_db"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    # Preserve all prior settings/API keys; replace only this project's DATABASE_URL and AGE switch.
    env_path = ROOT / "apps/api/.env"
    lines = env_path.read_text(encoding="utf-8").splitlines()
    lines = [line for line in lines if not line.startswith(("DATABASE_URL=", "AGE_ENABLED="))]
    lines += ["DATABASE_URL=" + config["database_url"], "AGE_ENABLED=1"]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in LOCAL.glob("pgsql17*.7z")}
    (LOCAL / "age-provisioning.json").write_text(json.dumps({"port": PORT, "postgres": "17.2", "extensions": versions,
        "bundle": "ShanGor/apache-age-windows PG17/v1.5.0-rc0", "download_sha256": hashes}, indent=2))
    print(f"Isolated AGE PostgreSQL ready on loopback:{PORT}; extensions {versions}. Existing PG18 preserved.")


if __name__ == "__main__":
    main()
