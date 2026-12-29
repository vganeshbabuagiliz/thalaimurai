"""Verify Compose isolation and exercise the actual Caddy routes without Azure.

Requires Docker Compose (or --compose-executable for its standalone binary).
With --caddy-executable, runs loopback-only synthetic proxy integration checks.
No database, provider credentials, certificate issuance or Azure calls are used.
"""
import argparse
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
HOST = "deployment.example.test"


def run(command, env):
    return subprocess.run(command, cwd=ROOT, env=env, check=True,
                          capture_output=True, text=True, timeout=45).stdout


def compose_check(command, env):
    model = json.loads(run(command + ["--env-file", "deploy/vm/.env.example",
        "-f", "compose.yaml", "config", "--format", "json"], env))
    services = model["services"]
    for name in ("api", "web"):
        assert not services[name].get("ports"), f"{name} must not publish a port"
        assert services[name]["read_only"], f"{name} needs a read-only root"
    ports = {(int(p["published"]), p["protocol"]) for p in services["proxy"]["ports"]}
    assert ports == {(80, "tcp"), (443, "tcp")}, "Unexpected public port"
    assert model["networks"]["app"]["internal"]
    assert set(services["web"]["networks"]) == {"app"}
    serialized = json.dumps(model)
    assert "synthetic-private-never-forward" not in serialized, "Host secret leaked into Compose"
    assert services["api"]["environment"]["DEV_AUTH_ENABLED"] == "0"
    assert services["api"]["environment"]["PUBLIC_ORIGIN"] == f"https://{HOST}"
    return {"compose_isolation": "passed"}


class Upstream(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        body = json.dumps({"service": self.server.label, "path": self.path,
                           "host": self.headers.get("Host")}).encode()
        ranged = self.headers.get("Range") == "bytes=0-3"
        self.send_response(206 if ranged else 200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Set-Cookie", "synthetic=private; Secure; HttpOnly; SameSite=Lax")
        if ranged:
            self.send_header("Content-Range", "bytes 0-3/8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def request(port, path, headers=None, method="GET"):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    supplied = {"Host": HOST, **(headers or {})}
    connection.request(method, path, headers=supplied)
    response = connection.getresponse()
    result = response.status, dict(response.getheaders()), response.read()
    connection.close()
    return result


def caddy_check(executable, env):
    adapted = json.loads(run([executable, "adapt", "--config", "deploy/vm/Caddyfile",
                              "--adapter", "caddyfile", "--validate"], env))
    upstreams = []
    for label in ("api", "web"):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
        server.label = label
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        upstreams.append(server)
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]

    # Exercise the adapted production routes on loopback HTTP with local stubs.
    # TLS provisioning is deliberately absent from this synthetic verification.
    adapted["apps"].pop("tls", None)
    servers = adapted["apps"]["http"]["servers"]
    assert len(servers) == 1
    server = next(iter(servers.values()))
    server["listen"] = [f"127.0.0.1:{port}"]
    server["automatic_https"] = {"disable": True}
    server.pop("tls_connection_policies", None)
    addresses = {"api:8000": f"127.0.0.1:{upstreams[0].server_port}",
                 "web:3000": f"127.0.0.1:{upstreams[1].server_port}"}

    def replace(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key == "dial" and child in addresses:
                    value[key] = addresses[child]
                else:
                    replace(child)
        elif isinstance(value, list):
            for child in value:
                replace(child)
    replace(adapted)
    process = None
    with tempfile.TemporaryDirectory(prefix="thalaimurai-proxy-") as directory:
        env = dict(env, XDG_DATA_HOME=directory, XDG_CONFIG_HOME=directory)
        config = Path(directory) / "caddy.json"
        config.write_text(json.dumps(adapted), encoding="utf-8")
        try:
            process = subprocess.Popen([executable, "run", "--config", str(config)],
                env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            for attempt in range(50):
                try:
                    response = request(port, "/")
                    break
                except (OSError, http.client.HTTPException) as error:
                    last_error = repr(error)
                    if process.poll() is not None:
                        raise AssertionError("Caddy stopped before accepting loopback requests")
                    time.sleep(.1)
            else:
                process.terminate()
                stdout, stderr = process.communicate(timeout=10)
                process = None
                raise AssertionError("Caddy did not become ready: " + last_error + "\n" + stderr.decode(errors="replace"))
            assert response[0] == 200 and json.loads(response[2])["service"] == "web"
            assert response[1]["Cache-Control"] == "no-store"
            for path in ("/api/health", "/api/v1/auth/callback?code=synthetic-private-never-forward"):
                status, headers, body = request(port, path)
                returned = json.loads(body)
                assert status == 200 and returned["service"] == "api" and returned["path"] == path
                assert returned["host"] == HOST
                assert "Secure; HttpOnly" in headers["Set-Cookie"]
            ranged = request(port, "/api/v1/interview/audio/original", {"Range": "bytes=0-3"})
            assert ranged[0] == 206 and ranged[1]["Content-Range"] == "bytes 0-3/8"
            oversized = request(port, "/api/v1/interview/contribution",
                                {"Content-Length": str(26*1024*1024+1)}, method="POST")
            assert oversized[0] == 413
            upstreams[0].shutdown()
            upstreams[0].server_close()
            failure = request(port, "/api/private?code=synthetic-private-never-forward",
                {"Authorization": "Bearer synthetic-private-never-forward",
                 "Cookie": "secret=synthetic-private-never-forward"})
            assert failure[0] == 502
        finally:
            if process:
                process.terminate()
                stdout, stderr = process.communicate(timeout=10)
            for upstream in upstreams:
                upstream.shutdown()
                upstream.server_close()
    assert b"synthetic-private-never-forward" not in stdout + stderr, "Proxy error log leaked request data"
    return {"caddy_config": "passed", "ui_api_routing": "passed",
            "cookie_and_range_forwarding": "passed", "oversized_upload": "passed",
            "proxy_failure_log_redaction": "passed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compose-executable", help="Standalone Compose executable; otherwise docker compose")
    parser.add_argument("--caddy-executable", help="Native Caddy executable for loopback proxy checks")
    args = parser.parse_args()
    env = dict(os.environ, PUBLIC_HOST=HOST, KEY_VAULT_URL="https://validation.vault.azure.net",
        DATABASE_URL="synthetic-private-never-forward", SESSION_SECRET="synthetic-private-never-forward",
        AZURE_STORAGE_CONNECTION_STRING="synthetic-private-never-forward",
        SARVAM_API_KEY="synthetic-private-never-forward", OIDC_CLIENT_SECRET="synthetic-private-never-forward",
        OIDC_DISCOVERY_URL="", OIDC_CLIENT_ID="", AZURE_CLIENT_ID="")
    command = [str(Path(args.compose_executable).resolve())] if args.compose_executable else ["docker", "compose"]
    evidence = compose_check(command, env)
    if args.caddy_executable:
        evidence.update(caddy_check(str(Path(args.caddy_executable).resolve()), env))
    evidence["docker_image_execution"] = "not_checked_by_this_script"
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
