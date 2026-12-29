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
| Release | API/Compose `c55f196f9f33`; existing UI image retained; active path `/opt/thalaimurai/current` |
| Key Vault | `kv-thalaimurai-prod`; VM system identity has vault-scoped Secrets User |
| Deployment artifacts | Private `deployment-staging` container on `stthalaimuraiprod5697`; VM reader scoped to that container |

Required database URL, stable random session secret, production Blob connection string,
Sarvam API key and dedicated SMTP credentials are populated in Key Vault. Secrets were
not included in the source archive or image builds. VM `.env` contains configuration
only. The initial curator allowlist is the operator's existing Azure account email;
change `MUSEUM_CREATOR_EMAILS` in the VM configuration if a different curator is needed.

## Live verification

Both Linux Docker images built successfully. Public DNS resolves to the VM.
The real API container loaded all required secrets through its managed identity and
successfully uploaded, read and deleted a synthetic blob in the private production
container. No family data or email was used in this verification.
The owner corrected the local administrator credential and authorized resuming.
Migrations through `0009` completed only in `thalaimurai_db`. Created dedicated login
`thalaimurai_app_prod`, with CONNECT/CREATE on that database and required public/AGE
schema data permissions. Native graph creation/query passed under this runtime role
with transaction rollback, without `LOAD 'age'`. No other application database was
migrated and no server restart or parameter change was needed for deployment.

The app is live at [https://thalaimurai.agiliztech.ai](https://thalaimurai.agiliztech.ai).
TLS validation and HTTP-to-HTTPS redirect passed. API and UI are healthy; Caddy is
running. Snapshot memory: API 87 MiB, UI 52 MiB, proxy 17 MiB. This is an idle smoke
snapshot, not a concurrency or media-processing capacity result.

Hosted checks passed:

- Anonymous museum/profile access denied, missing CSRF denied, invalid OTP denied;
  secure/HttpOnly cookie and no-store/privacy headers present.
- One explicitly authorized OTP email sent to the owner. Owner supplied the received
  code; successful sign-in, session/CSRF rotation, museum list access, OTP replay denial
  and sign-out revocation passed. The test session was signed out.
- Fixed fictional demo seeded with two real Sarvam synthetic speech readings, stored
  in private Blob. Demo start/end, approved story, native AGE traversal, image and
  both WAV downloads/ranges passed. Guest access did not unlock private museum APIs;
  an unknown demo exhibit was denied.
- Browser: welcome, demo gallery/exhibit, source selection and audio playback passed.
  Checked 390px and 320px layouts; no horizontal overflow at 320px. Reset browser
  viewport after testing.

Remaining release acceptance: physical phone camera/microphone/PWA installation,
second-device private QR enrollment, full hosted curator-to-relative recording and
review/deletion flow, Tamil language review and load/concurrency behavior. These
checks are not established by the hosted smoke tests or the earlier mocked suites.

No shared administrator password was stored in Key Vault or the deployment archive.
The VM-only handoff private key was removed after successful provisioning. The app
uses only its dedicated runtime database credential. The running VM incurs normal
compute/disk/IP charges. Do not reset the shared administrator password without
separate authorization.

## Operator locations

- Bootstrap: [bootstrap.sh](bootstrap.sh).
- Ignored local deployment inputs/scripts: `.local/deployment/`; SSH key is local only,
  and SSH is not exposed by the VM network rules.
- VM build log: `/var/log/thalaimurai-build.log`.
- VM runtime configuration: `/opt/thalaimurai/current/deploy/vm/.env`.
- For a future administrator handoff, generate a fresh VM-only transfer key. The
  completed deployment's temporary key has been removed; its ciphertext is not reusable.

Do not push a new release merely to publish operational status. No repository push
or hackathon submission was authorized by this deployment request.

## Seven-day verified-email testing window — 29 December 2026

Owner approved adding the second owner account and allowing any email-verified tester
to create a private museum for a week. Both owner addresses remain in the private
operational allowlist. Deployed API/Compose release `c55f196f9f33`; application image
`thalaimurai-api:c55f196f9f33`, existing UI image retained. No database migration needed.

`MUSEUM_OPEN_SIGNUP_UNTIL=2027-01-05T14:00:23Z` expires at **5 January 2027,
19:30:23 IST**. Requests check expiry directly; no scheduled restart is needed.
After expiry, only allowlisted creators can create more museums. Existing users keep
access to museums they created or were invited to. Sign-in, OTP limits, CSRF and
museum membership remain mandatory throughout the testing period.

API regression suite: **177 passed**, one upstream Starlette/AnyIO deprecation
warning. Healthy API/UI and live HTTPS/demo/AGE/media checks passed after deployment.
To disable testing early, clear the deadline in the current VM environment file and
run `docker compose --env-file deploy/vm/.env up -d --no-build` from
`/opt/thalaimurai/current`. Do not run an older release's scripts to change current
configuration. No new OTP emails were sent for this update.

Deployed-container integration with the real PostgreSQL database verified that a
non-allowlisted synthetic user could create a museum and a second synthetic user
was denied access to it. OTP delivery was stubbed only for these disposable test
addresses; this does not claim an additional real-mailbox test. All synthetic users,
museum, memberships and challenges were cleaned up.
