# Thalaimurai email OTP sign-in

Owner approved app-owned email OTP instead of Auth0 on 29 December 2026 (ADR-12). No Auth0 client, Google OAuth client or user passwords are required. The SMTP identity is an Entra service identity for delivery, not a user login provider.

## Provisioned delivery

- Existing service: `acs-agilio-review-ci`, resource group `rg-repere-pilot-ci`, MCPP.
- Existing verified domain: `mail.feedback.agiliz.tech`.
- Dedicated sender: `thalaimurai@mail.feedback.agiliz.tech`, display name Thalaimurai.
- Dedicated SMTP resource: `smtp-thalaimurai-prod`, login `thalaimurai-smtp`.
- MCPP tenant: `f5b400dc-b442-4ce9-9ad7-5a87a7e8a2e5`.
- Entra application: `Thalaimurai SMTP`, client ID `38f24b79-ee1a-476e-8e14-92607fdaa475`, service principal `7e5aec3b-3e6f-4b60-8ddc-46e5c6d31633`.
- Communication and Email Service Owner role is scoped only to the existing Communication Service, as required for ACS SMTP. No Graph mail permissions were added. Existing SMTP identities/senders were not modified.
- `smtp.azurecomm.net:587`, certificate-verified STARTTLS. Key Vault `kv-thalaimurai-prod` contains `thalaimurai-smtp-username` and `thalaimurai-smtp-password`. Password was generated and stored directly, never printed or committed. Credential expiry: 27 June 2027; schedule rotation before expiry and restart the API afterward.

An initial identity was created in the wrong tenant because of Azure CLI Graph tenant selection. It and its single dangling role were removed after creating the correct MCPP identity and rotating the new vault password. Final Entra client authentication and SMTP authentication both passed. No emails were sent during verification.

## Deployment

Build the updated API/UI images. Run migration **0009** with the approved database migration identity; it creates `email_challenges` and `email_rates`. No cloud database migration was performed by this change. Existing users/memberships are not automatically merged with a newly verified email identity.

In ignored `deploy/vm/.env`:

```dotenv
EMAIL_OTP_ENABLED=1
MUSEUM_CREATOR_EMAILS=your-curator-email@example.com
OIDC_DISCOVERY_URL=
OIDC_CLIENT_ID=
```

`MUSEUM_CREATOR_EMAILS` is a comma-separated, case-insensitive allowlist for museum creation. With no active testing window, empty means nobody may create a museum. Verified users otherwise receive no membership automatically; viewers still need an explicit invitation and acceptance. Contributors still use their scoped accountless interviews.

Owner-approved testing exception, 29 December: `MUSEUM_OPEN_SIGNUP_UNTIL` accepts a timezone-aware ISO timestamp (prefer UTC with `Z`). Until that instant, any user who completes email OTP can create a private museum. Empty, malformed, timezone-less and expired values deny this exception. Allowlisted creators continue to work after expiry. Existing memberships and museums are retained; the window controls new museum creation only. OIDC creator rules, email verification, CSRF, private resource authorization and invitations are unchanged.

The live testing window is seven days from deployment, as requested by the owner. Both owner addresses remain on the private operational allowlist for creation after expiry. To close testing early, clear `MUSEUM_OPEN_SIGNUP_UNTIL` in the VM `.env` and recreate the API with Compose; `restart` alone does not reload environment settings. To extend testing, set a new explicit UTC deadline and recreate the API. Expiry itself is checked on each creation request and needs no restart.

Compose supplies the SMTP host/sender and the API bootstrap fetches its two credentials from Key Vault. No SMTP password belongs in the web image, build arguments or host Compose file. The existing uploader supports SMTP_USERNAME/SMTP_PASSWORD entries if the operator later rotates them through a private file. Ordinary local development keeps EMAIL_OTP_ENABLED=0 unless valid SMTP settings are supplied; tests always mock delivery.

Recreate the API after environment/image changes, then open the welcome screen or viewer invitation. Enter an email, request the code and verify it. The backend rotates its server-revocable session and CSRF token, preserves pending viewer invitations and restricts return destinations to existing internal museum/exhibit routes. No additional application authentication service is needed. Legacy OIDC code remains available for backwards compatibility but is not configured or required by this deployment.

## Behavior and limits

Six-digit codes expire after five minutes, can be used once, are tied to the requesting browser, and allow at most five verification attempts. Resending replaces the prior challenge; requests have a 60-second cooldown, five sends per email/hour, 100 per directly connected client IP/hour and 200 globally/hour. The reverse proxy is the directly connected client in this deployment, so the IP limit is conservatively shared; untrusted forwarded-IP headers are not used to bypass it.

Only keyed code hashes are stored. Email addresses are private database records, not logs. Challenges older than a day and expired rate windows are cleaned during code requests. PostgreSQL transaction advisory locking serializes challenge/rate/session transitions across API processes. Delivery occurs after database reservation; failure prevents verification and provides a safe retry message. SMTP provider messages, credentials and codes are not logged. API access logs stay disabled.

Limits intentionally persist across restarts and browsers. Authenticated users remain subject to museum membership, publication, consent and deletion boundaries. Disabling email OTP rejects existing email-authenticated sessions. Revocation/sign-out still checks server-side sessions.

## Evidence and remaining gates

172 API tests passed including OTP, migration and Key Vault coverage. 39 web tests passed; TypeScript and production standalone build passed. Compose validation passed. Real SMTP TLS/login and Entra credential checks passed, with zero emails sent. Actual delivery to the user's mailbox, live PostgreSQL concurrent-session behavior, deployment, native-device and hosted end-to-end acceptance remain unverified. The existing machine-to-Azure SQL connectivity limitation still applies.

References: [ACS SMTP authentication](https://learn.microsoft.com/en-us/azure/communication-services/quickstarts/email/send-email-smtp/smtp-authentication), [OWASP authentication guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).
