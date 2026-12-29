"""Run the PowerShell uploader against a fake az CLI, with no Azure calls."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "sync-keyvault-secrets.ps1"
SUBSCRIPTION = "56972039-a3c4-47b2-9550-789b045d0753"
PWSH = shutil.which("pwsh")
if not PWSH and os.name == "nt":
    bundled = Path.home() / ".cache/codex-runtimes/codex-primary-runtime/dependencies/native/powershell/pwsh.exe"
    if bundled.is_file():
        PWSH = str(bundled)

FAKE_AZ = r'''
import json, os, pathlib, sys

args = sys.argv[1:]
state_path = pathlib.Path(os.environ["KV_SYNC_TEST_STATE"])
log_path = pathlib.Path(os.environ["KV_SYNC_TEST_LOG"])
state = json.loads(state_path.read_text(encoding="utf-8"))
record = {"args": args}

def flag(name, default=None):
    return args[args.index(name)+1] if name in args else default

def log():
    with log_path.open("a", encoding="utf-8") as output:
        output.write(json.dumps(record) + "\n")

if args[:2] == ["keyvault", "show"]:
    log()
    if state.get("fail_vault"):
        print("ERROR: (Forbidden) synthetic-private-provider-payload", file=sys.stderr)
        sys.exit(1)
    print(json.dumps({"id": "/subscriptions/" + flag("--subscription") + "/resourceGroups/test/providers/Microsoft.KeyVault/vaults/test-vault",
        "name": "test-vault", "properties": {"vaultUri": "https://test-vault.vault.azure.net/",
        "enableRbacAuthorization": True}}))
elif args[:3] == ["keyvault", "secret", "show"]:
    name = flag("--name")
    log()
    if state.get("fail_read") in (True, name):
        print("ERROR: (Forbidden) synthetic-private-provider-payload", file=sys.stderr)
        sys.exit(1)
    if name not in state["secrets"]:
        print("ERROR: (SecretNotFound) The secret was not found.", file=sys.stderr)
        sys.exit(3)
    value = state["secrets"][name]
    if flag("--query") == "value":
        print(value if flag("--output") == "tsv" else json.dumps(value))
    else:
        print(json.dumps({"value": value, "attributes": {"enabled": True}}))
elif args[:3] == ["keyvault", "secret", "set"]:
    name = flag("--name")
    filename = flag("--file")
    if filename:
        path = pathlib.Path(filename)
        record["file"] = filename
        record["exists_during_call"] = path.is_file()
        record["mode_during_call"] = path.stat().st_mode & 0o777
        value = path.read_text(encoding="utf-8-sig")
    else:
        value = flag("--value")
    record["supplied_value"] = value
    log()
    if state.get("fail_write") in (True, name):
        print("ERROR: synthetic-private-provider-payload " + str(value), file=sys.stderr)
        sys.exit(1)
    state["secrets"][name] = value
    state_path.write_text(json.dumps(state), encoding="utf-8")
else:
    log()
    print("Unsupported fake Azure CLI call", file=sys.stderr)
    sys.exit(9)
'''


@unittest.skipUnless(PWSH, "PowerShell 7 is required")
class KeyVaultSyncTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="thalaimurai-kv-sync-")
        self.addCleanup(self.temporary.cleanup)
        self.folder = Path(self.temporary.name)
        self.state_path = self.folder / "state.json"
        self.log_path = self.folder / "calls.jsonl"
        self.env_path = self.folder / ".env.kv"
        fake = self.folder / "fake_az.py"
        fake.write_text(FAKE_AZ, encoding="utf-8")
        if os.name == "nt":
            command = self.folder / "az.cmd"
            command.write_text(f'@"{sys.executable}" "{fake}" %*\n', encoding="utf-8")
        else:
            command = self.folder / "az"
            command.write_text(f'#!{sys.executable}\n' + FAKE_AZ, encoding="utf-8")
            command.chmod(0o700)
        self.process_env = dict(os.environ, PATH=str(self.folder) + os.pathsep + os.environ.get("PATH", ""),
            KV_SYNC_TEST_STATE=str(self.state_path), KV_SYNC_TEST_LOG=str(self.log_path))
        self.set_state()

    def set_state(self, secrets=None, **flags):
        self.state_path.write_text(json.dumps({"secrets": secrets or {}, **flags}), encoding="utf-8")

    def calls(self):
        return [json.loads(line) for line in self.log_path.read_text(encoding="utf-8").splitlines()] if self.log_path.exists() else []

    def state(self):
        return json.loads(self.state_path.read_text(encoding="utf-8"))["secrets"]

    def invoke(self, text, *extra, bom=False):
        self.env_path.write_text(text, encoding="utf-8-sig" if bom else "utf-8")
        return subprocess.run([PWSH, "-NoProfile", "-File", str(SCRIPT), "-VaultName", "test-vault",
            "-EnvFile", str(self.env_path), "-SubscriptionId", SUBSCRIPTION, *extra],
            cwd=self.folder, env=self.process_env, capture_output=True, text=True, timeout=30)

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def writes(self):
        return [call for call in self.calls() if call["args"][:3] == ["keyvault", "secret", "set"]]

    def test_first_run_adds_mapped_and_custom_keys_without_secret_arguments(self):
        result = self.invoke("DATABASE_URL=synthetic-private-db\nAZURE_STORAGE_CONNECTION_STRING=synthetic-private-storage\nEXTRA_API_KEY=synthetic-private-extra\ncustom-secret=synthetic-private-custom\n")
        self.assert_success(result)
        self.assertEqual(self.state(), {"thalaimurai-database-url": "synthetic-private-db",
            "thalaimurai-storage-connection-string": "synthetic-private-storage",
            "thalaimurai-extra-api-key": "synthetic-private-extra", "custom-secret": "synthetic-private-custom"})
        for call in self.calls():
            self.assertIn("--subscription", call["args"])
            self.assertEqual(call["args"][call["args"].index("--subscription")+1], SUBSCRIPTION)
            self.assertNotIn("--value", call["args"])
            self.assertNotIn("synthetic-private", " ".join(call["args"]))
        for call in self.writes():
            self.assertTrue(call["exists_during_call"])
            self.assertFalse(Path(call["file"]).exists())
            if os.name != "nt":
                self.assertEqual(call["mode_during_call"], 0o600)
        self.assertNotIn("synthetic-private", result.stdout + result.stderr)

    def test_repeat_updates_changed_adds_new_skips_unchanged_blank_and_omitted(self):
        self.set_state({"thalaimurai-session-secret": "unchanged", "thalaimurai-sarvam-api-key": "old",
            "omitted-secret": "keep", "thalaimurai-oidc-client-secret": "keep-blank"})
        result = self.invoke("SESSION_SECRET=unchanged\nSARVAM_API_KEY=new\nNEW_KEY=added\nOIDC_CLIENT_SECRET=\n")
        self.assert_success(result)
        self.assertEqual(self.state()["omitted-secret"], "keep")
        self.assertEqual(self.state()["thalaimurai-oidc-client-secret"], "keep-blank")
        self.assertEqual(self.state()["thalaimurai-sarvam-api-key"], "new")
        self.assertEqual(len(self.writes()), 2)
        self.log_path.unlink()
        self.assert_success(self.invoke("SESSION_SECRET=unchanged\nSARVAM_API_KEY=new\nNEW_KEY=added\nOIDC_CLIENT_SECRET=\n"))
        self.assertEqual(self.writes(), [])

    def test_quotes_bom_crlf_and_literal_punctuation_are_preserved(self):
        value = "  literal # = $env:HOME $(do-not-run) `ticks` ; & | \\path  "
        result = self.invoke("# comments\r\nexport SARVAM_API_KEY='" + value + "' # trailing note\r\nEXTRA_KEY=abc#fragment=more # comment\r\n", bom=True)
        self.assert_success(result)
        self.assertEqual(self.state()["thalaimurai-sarvam-api-key"], value)
        self.assertEqual(self.state()["thalaimurai-extra-key"], "abc#fragment=more")

    def test_invalid_input_is_fully_rejected_before_azure_calls(self):
        cases = ("GOOD_KEY=would-write\nnot a key=bad\n", "GOOD_KEY=first\nGOOD_KEY=second\n",
            "DATABASE_URL=first\nthalaimurai-database-url=second\n", "GOOD_KEY='unclosed\n",
            "GOOD_KEY=ok\nBROKEN_LINE\n", "GOOD_KEY=\"value\" trailing-text\n")
        for text in cases:
            with self.subTest(text=text):
                if self.log_path.exists():
                    self.log_path.unlink()
                result = self.invoke(text)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.calls(), [])
                self.assertEqual(self.state(), {})

    def test_read_failure_prevents_all_writes_and_hides_provider_text(self):
        self.set_state(fail_read="thalaimurai-second-key")
        result = self.invoke("FIRST_KEY=synthetic-private-first\nSECOND_KEY=synthetic-private-second\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.writes(), [])
        self.assertNotIn("synthetic-private", result.stdout + result.stderr)

    def test_failed_write_cleans_temp_file_without_leaking_value(self):
        self.set_state(fail_write=True)
        result = self.invoke("SARVAM_API_KEY=synthetic-private-write\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(self.writes()), 1)
        self.assertFalse(Path(self.writes()[0]["file"]).exists())
        self.assertNotIn("synthetic-private", result.stdout + result.stderr)

    def test_check_only_validates_offline_without_azure_calls(self):
        result = self.invoke("NEW_KEY=synthetic-private-check\n", "-CheckOnly")
        self.assert_success(result)
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.state(), {})

    def test_custom_prefix_maps_application_keys_but_preserves_literal_names(self):
        result = self.invoke("SESSION_SECRET=custom\nexisting-name=literal\n", "-Prefix", "family-test")
        self.assert_success(result)
        self.assertEqual(self.state(), {"family-test-session-secret": "custom", "existing-name": "literal"})

    def test_quoted_comment_is_not_part_of_value_and_escapes_stay_literal(self):
        result = self.invoke('EXTRA_KEY="literal \\"quotes\\" # value" # comment "not data"\n')
        self.assert_success(result)
        self.assertEqual(self.state()["thalaimurai-extra-key"], r'literal \"quotes\" # value')

    def test_blank_only_input_and_oversized_utf8_value_make_no_azure_calls(self):
        self.assert_success(self.invoke("DATABASE_URL=\nSESSION_SECRET='  '\n"))
        self.assertEqual(self.calls(), [])
        result = self.invoke("NEW_KEY=" + "\u20b9" * 9000 + "\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main()
