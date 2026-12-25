"""Prepare a private project-local PostgreSQL cluster and Blob emulator config.
Run with apps/api/.venv/Scripts/python tools/local_services.py.
Only .local/ under this project is initialized; existing databases are untouched.
"""
from pathlib import Path
import json
import os
import secrets
import socket
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / ".local"
LOCAL.mkdir(exist_ok=True)
PG = Path(os.environ.get("POSTGRES_BIN", r"C:\Program Files\PostgreSQL\18\bin"))
FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def run(args):
    subprocess.run([str(a) for a in args], check=True, creationflags=FLAGS)


def listening(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


config_path = LOCAL / "services.json"
if config_path.exists():
    config = json.loads(config_path.read_text())
else:
    config = {"pg_password": secrets.token_urlsafe(32), "blob_key": __import__("base64").b64encode(secrets.token_bytes(32)).decode(), "session_secret": secrets.token_urlsafe(48)}
    config_path.write_text(json.dumps(config), encoding="utf-8")
cluster = LOCAL / "postgres"
if not (cluster / "PG_VERSION").exists():
    if listening(55439):
        raise SystemExit("Port 55439 is in use. Refusing to initialize or attach to another database.")
    password_file = LOCAL / "pg-password.tmp"
    password_file.write_text(config["pg_password"], encoding="utf-8")
    try:
        run([PG / "initdb.exe", "-D", cluster, "-U", "thalaimurai", "--pwfile", password_file, "--auth=scram-sha-256", "--encoding=UTF8", "--locale=C"])
    finally:
        password_file.unlink(missing_ok=True)
if not listening(55439):
    run([PG / "pg_ctl.exe", "-D", cluster, "-l", LOCAL / "postgres.log", "-o", "-h 127.0.0.1 -p 55439", "-w", "start"])
import psycopg
from psycopg import sql
with psycopg.connect(host="127.0.0.1", port=55439, user="thalaimurai", password=config["pg_password"], dbname="postgres", autocommit=True) as connection:
    if not connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", ("thalaimurai_db",)).fetchone():
        connection.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier("thalaimurai_db"), sql.Identifier("thalaimurai")))

blob_connection = f"DefaultEndpointsProtocol=http;AccountName=thalaimurailocal;AccountKey={config['blob_key']};BlobEndpoint=http://127.0.0.1:10039/thalaimurailocal;"
if not listening(10039):
    env = os.environ.copy()
    env["AZURITE_ACCOUNTS"] = f"thalaimurailocal:{config['blob_key']}"
    log = open(LOCAL / "azurite.log", "ab")
    subprocess.Popen(["node", str(ROOT / "tools/node_modules/azurite/dist/src/blob/main.js"), "--blobHost", "127.0.0.1", "--blobPort", "10039", "--location", str(LOCAL / "blob"), "--skipApiVersionCheck", "--silent"], env=env, stdout=log, stderr=log, creationflags=FLAGS)
    for _ in range(60):
        if listening(10039):
            break
        time.sleep(.25)
from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import ResourceExistsError
client = BlobServiceClient.from_connection_string(blob_connection)
try:
    client.create_container("thalaimurai-private", public_access=None)
except ResourceExistsError:
    pass
if client.get_container_client("thalaimurai-private").get_container_properties().get("public_access"):
    raise SystemExit("Local Blob container is unexpectedly public.")
env_path = ROOT / "apps/api/.env"
if not env_path.exists():
    env_path.write_text(f"APP_ENV=development\nDEV_AUTH_ENABLED=1\nDATABASE_URL=postgresql+psycopg://thalaimurai:{config['pg_password']}@127.0.0.1:55439/thalaimurai_db\nSESSION_SECRET={config['session_secret']}\nPUBLIC_ORIGIN=http://127.0.0.1:3000\nAZURE_STORAGE_CONNECTION_STRING={blob_connection}\nAZURE_STORAGE_CONTAINER=thalaimurai-private\n", encoding="utf-8")
    print("Wrote ignored local API configuration.")
else:
    print("Existing API .env preserved; verify its local-service settings if needed.")
print("Project-local PostgreSQL: 127.0.0.1:55439; Azure Blob emulator: 127.0.0.1:10039. No shared infrastructure changed.")
