# Azure deployment checkpoint — 29 December 2026

Owner authorized creating the selected VM and deploying/testing the application.

| Component | Provisioned configuration |
|---|---|
| Subscription | MCPP Subscription, `56972039-a3c4-47b2-9550-789b045d0753` |
| Resource group / region | `rg-thalaimurai-prod-ci` / Central India |
| VM | `vm-thalaimurai-prod-ci`, Standard_D2als_v6, Ubuntu 24.04, 2 vCPU / 4 GiB |
| OS disk | 64 GiB Standard SSD; Trusted Launch, secure boot and vTPM |
| Public address | `20.204.83.250` |
| DNS | `thalaimurai.agiliztech.ai`, A record in the existing Azure DNS zone |
| Inbound access | TCP 80/443 only; administration through Azure Run Command |
| Container runtime | Docker 29.10.2, Compose 5.8.1; 2 GiB swap |
| Release | Committed source `67f410e`, built on the VM in `/opt/thalaimurai/releases/67f410e` |
| Key Vault | `kv-thalaimurai-prod`; VM system identity has vault-scoped Secrets User |
| Deployment artifacts | Private `deployment-staging` container on `stthalaimuraiprod5697`; VM reader scoped to that container |

Required database URL, stable random session secret, production Blob connection string,
Sarvam API key and dedicated SMTP credentials are populated in Key Vault. Secrets were
not included in the source archive or image builds. VM `.env` contains configuration
only. The initial curator allowlist is the operator's existing Azure account email;
change `MUSEUM_CREATOR_EMAILS` in the VM configuration if a different curator is needed.

## Verification and blocker

Both Linux Docker images built successfully. Public DNS resolves to the VM.
The real API container loaded all required secrets through its managed identity and
successfully uploaded, read and deleted a synthetic blob in the private production
container. No family data or email was used in this verification.
PostgreSQL is reachable from the VM, but rejected the administrator credential from
the ignored `.local/postgres-admin.env`. No application database migrations, runtime
role grants or graph probes completed. The existing database/server configuration
was not changed by this failed authentication attempt.

The app is **not live yet**. HTTPS issuance, application startup, native AGE under the
runtime role, fictional demo seeding, email delivery and hosted end-to-end tests remain
pending. Correct `PGPASSWORD` locally and resume the encrypted provisioning step.
No shared administrator password was stored in Key Vault or the deployment archive.
The dedicated runtime credential in Key Vault is reserved for `thalaimurai_app_prod`.

The VM is running and incurs compute/disk/IP charges while database access is blocked.
Do not reset the shared server administrator password without separate authorization.

## Operator locations

- Bootstrap: [bootstrap.sh](bootstrap.sh).
- Ignored local deployment inputs/scripts: `.local/deployment/`; SSH key is local only,
  and SSH is not exposed by the VM network rules.
- VM build log: `/var/log/thalaimurai-build.log`.
- VM runtime configuration: `/opt/thalaimurai/releases/67f410e/deploy/vm/.env`.
- Temporary encrypted database handoff uses a VM-only private key in
  `/run/thalaimurai-provision/transfer.key`; remove it after successful provisioning.

Do not push a new release merely to publish operational status. No repository push
or hackathon submission was authorized by this deployment request.
