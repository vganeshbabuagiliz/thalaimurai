# Test and production Blob storage

Created with Azure CLI on 29 December 2026 under the owner's instruction, in MCPP Subscription (`56972039-a3c4-47b2-9550-789b045d0753`), Central India.

| Environment | Storage account | Resource group | Container |
|---|---|---|---|
| Cloud-connected local testing | `stthalaimuraitest5697` | `rg-thalaimurai-test-ci` | `thalaimurai-private` |
| Production | `stthalaimuraiprod5697` | `rg-thalaimurai-prod-ci` | `thalaimurai-private` |

Both are StorageV2, Standard_LRS, Hot tier. HTTPS is required, minimum TLS is 1.2, and account-level `allowBlobPublicAccess` is false. Both containers were explicitly created with `--public-access off`; subsequent management reads report publicAccess `None` (private). Shared-key authentication remains enabled for the existing connection-string storage adapter. Container creation/verification used Azure management-plane authorization and did not retrieve account keys.

Live unauthenticated container listing requests to both HTTPS Blob endpoints were denied with HTTP 409 / `PublicAccessNotPermitted`. No family data or synthetic blobs were uploaded. This verifies anonymous access denial; authenticated application upload/playback/deletion acceptance is still pending.

## Application configuration

- Local cloud testing: put the **test account** connection string in ignored `apps/api/.env` as `AZURE_STORAGE_CONNECTION_STRING`, with `AZURE_STORAGE_CONTAINER=thalaimurai-private`. The existing Azurite setup remains available; its settings were not changed by provisioning these accounts.
- Production: put the **production account** connection string in the ignored root `.env.kv` entry `AZURE_STORAGE_CONNECTION_STRING`, then run the existing [Key Vault uploader](KEY_VAULT.md). It maps to `thalaimurai-storage-connection-string`, consumed by the API container's Key Vault bootstrap. The production container name is already the Compose default.
- Account connection strings/keys were not fetched, stored or printed during this task. Obtain them through an authorized operator workflow and keep values out of Git and chat.
- Private containers require authenticated data requests. They are not private network endpoints; future network restrictions/private endpoints are separate infrastructure choices.

Both accounts have independent credentials/settings. The dedicated test resource group was created; the existing Thalaimurai production group was reused. Existing storage accounts were not changed. No database, VM, DNS or application deployment changes were performed.

References: [Disable anonymous Blob access](https://learn.microsoft.com/en-us/azure/storage/blobs/anonymous-read-access-configure), [Azure CLI container management](https://learn.microsoft.com/en-us/cli/azure/storage/container-rm?view=azure-cli-latest).
