# Key Vault and repeatable secret upload

Created with Azure CLI on **29 December 2026**, under the owner's instruction:

| Setting | Value |
|---|---|
| Subscription | MCPP Subscription (`56972039-a3c4-47b2-9550-789b045d0753`) |
| Resource group | `rg-thalaimurai-prod-ci` |
| Region | `centralindia` |
| Vault | `kv-thalaimurai-prod` |
| URI | `https://kv-thalaimurai-prod.vault.azure.net/` |
| SKU / access | Standard / Azure RBAC |
| Recovery | Soft delete enabled, 90 days; purge protection not enabled |
| Network | Public endpoint with authenticated RBAC access; no Azure-services bypass. VM/network restrictions remain to be configured. |

The existing MCPP tenant user was granted **Key Vault Secrets Officer**, scoped only to this vault, to run uploads. Vault provisioning succeeded and listing secret metadata returned an empty list. No secret values have been uploaded. The VM runtime identity does not exist yet; assign its later **Key Vault Secrets User** read access separately. Other existing vaults/resources were not changed. The active CLI subscription was not switched.

## Private input file

A blank repository-root `.env.kv` was created from [keyvault-secrets.example](keyvault-secrets.example). It and `.env.kv.*` backups are ignored by Git; it is not a tracked file. Existing filled input files must never be overwritten or copied into a Docker image.

Fill entries as information becomes available:

```dotenv
DATABASE_URL=
SESSION_SECRET=
AZURE_STORAGE_CONNECTION_STRING=
SARVAM_API_KEY=
OIDC_CLIENT_SECRET=
```

Leave unknown values empty. Do not put placeholder text in an entry intended to be skipped: only blank values are skipped. PostgreSQL details remain pending. The blank template is tracked for reproducibility; values belong only in the ignored input file. Keep that file readable only by the operator.

## Commands

Run in PowerShell **7.2 or later**, with Azure CLI installed and signed in, from the repository root:

```powershell
# Validate file syntax/names offline. This makes no Azure calls or changes.
pwsh -File tools/sync-keyvault-secrets.ps1 -VaultName kv-thalaimurai-prod -CheckOnly

# Create missing secrets and update changed values.
pwsh -File tools/sync-keyvault-secrets.ps1 -VaultName kv-thalaimurai-prod
```

The default input is the repository-root `.env.kv`, the default subscription is the MCPP ID above and the default prefix is `thalaimurai`. Overrides:

```powershell
pwsh -File tools/sync-keyvault-secrets.ps1 -VaultName kv-thalaimurai-prod -EnvFile 'C:\private\my-app.env.kv' -SubscriptionId 56972039-a3c4-47b2-9550-789b045d0753 -Prefix thalaimurai
```

The vault must already exist. The script creates **secrets**, not replacement vaults or permissions. It uses explicit subscription arguments and does not change the active CLI subscription.

## Repeat behavior

- Missing nonblank secret: create it.
- Existing secret with a changed value: create a new secret version containing the new value.
- Existing secret with exactly the same value: skip it, without creating another version.
- Blank entry or a key removed from the file: preserve the current vault secret. The script never deletes secrets.
- Invalid input, duplicate keys/mapped names or an oversized value: stop before contacting Azure.
- Normal mode completes all populated-secret read checks before the first write; authorization/network errors are not treated as missing secrets.
- A write failure stops the run. Uploads are not a cross-secret transaction; successfully completed writes remain, and a repeat run skips unchanged entries and resumes remaining work.

Disabled, expired or otherwise inaccessible existing secrets can cause a read error; resolve their metadata/access explicitly rather than treating that error as permission to replace them. The script synchronizes values; it does not change access roles, expiry or recovery policy.

## Names and literal values

| Input key | Vault secret name |
|---|---|
| `DATABASE_URL` | `thalaimurai-database-url` |
| `SESSION_SECRET` | `thalaimurai-session-secret` |
| `AZURE_STORAGE_CONNECTION_STRING` | `thalaimurai-storage-connection-string` |
| `SARVAM_API_KEY` | `thalaimurai-sarvam-api-key` |
| `OIDC_CLIENT_SECRET` | `thalaimurai-oidc-client-secret` |
| `EXTRA_SERVICE_KEY` | `thalaimurai-extra-service-key` |
| `another-literal-secret` | `another-literal-secret` (used as written) |

The Docker bootstrap reads the five defined application secrets above (OIDC only when configured). Uploading an additional name does not automatically make the application consume it.

UTF-8/BOM and Windows line endings are supported. Use one `KEY=value` per line. Single/double quotes are delimiters, not shell evaluation; `$`, `=`, `;`, backslashes and embedded text are not executed or expanded. An unquoted `#` preceded by whitespace starts an inline comment; quote values containing that sequence or intentional leading/trailing spaces. Quoted escapes remain literal, not decoded. Multiline secret values are outside this dotenv format. Empty/whitespace-only entries are skipped. Values are limited to 25 KiB UTF-8 and mapped names to 127 characters.

The script suppresses provider output and never passes values through `--value`. It writes each update to a temporary UTF-8 file in a current-user-only directory, passes its path using `az keyvault secret set --file`, and deletes it in `finally`. This avoids secret values in shell history/process arguments; privileged administration of the operator machine remains a trust boundary. Do not run the uploader inside a verbose shell transcript or enable CLI debug logging around secret operations.

## Verification

Ten automated tests passed using actual PowerShell and a fake Azure CLI, including create/update/repeat/blank behavior, literal values, malformed input, permission failures, error redaction and temporary-file cleanup. No test writes to Azure were made. Live checks verified the new vault and secret-metadata read access only; the first real import is left to the owner after filling `.env.kv`.

Suggested DNS: **`https://thalaimurai.agiliztech.ai`**. Create an A record named `thalaimurai`, targeting the future VM's static public IPv4 (TTL 300 is a reasonable initial choice). UI and API share the hostname; no separate API DNS record is needed for this Compose setup. The corresponding OIDC callback is `https://thalaimurai.agiliztech.ai/api/v1/auth/callback`. No DNS record was created by this work.

References: [Azure CLI secret set](https://learn.microsoft.com/en-us/cli/azure/keyvault/secret?view=azure-cli-latest#az-keyvault-secret-set), [Key Vault RBAC](https://learn.microsoft.com/en-us/azure/key-vault/general/rbac-guide), [soft-delete behavior](https://learn.microsoft.com/en-us/azure/key-vault/general/soft-delete-overview).
