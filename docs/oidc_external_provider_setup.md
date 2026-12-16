# OIDC External Provider Setup (Microsoft Entra ID)

Status: **integration implemented and protocol-tested; real external provider NOT CONFIGURED**.
No Entra tenant, client ID, or secret is available in this environment, so live login is **BLOCKED**.

## What is implemented
- Authorization Code Flow with **PKCE S256**, transaction **state**, and **nonce** (BFF, server-side callback).
- `/auth/oidc/login` redirects to the IdP; `/auth/oidc/callback` exchanges the code, verifies the ID token, maps the identity, and sets an **HttpOnly, SameSite=Lax** session cookie.
- ID token verification: RS256 allowlist, JWKS with rotation, `iss`, `aud`, `exp`, `iat`, `nbf`, `sub`, and `nonce`.
- Tenant allowlist (`tid`), explicit identity linking, disabled-account rejection.
- Roles are server-authoritative (`external_identities.role`); no email-domain or group auto-escalation.
- State is single-use (replay rejected); the authorization code is single-use at the IdP.
- Client secret and tokens never reach the browser.

## Entra configuration steps
1. Entra admin center -> Applications -> App registrations -> New registration.
2. Supported account types: single tenant.
3. Redirect URI (Web): the exact `PHARMAGUARD_OIDC_REDIRECT_URI`, e.g. `https://host/auth/oidc/callback` (HTTP localhost only for local dev).
4. Certificates & secrets -> New client secret. Store it outside the repo.
5. API permissions/scopes: `openid profile email`.
6. Assign test users (or use groups).
7. Note the tenant ID, client ID, and the tenant-scoped issuer:
   `https://login.microsoftonline.com/<tenant-id>/v2.0`.

## Environment variables
```text
PHARMAGUARD_AUTH_MODE=oidc
PHARMAGUARD_AUTH_SECRET=<session signing secret, external>
PHARMAGUARD_AUTH_ISSUER=pharmaguard
PHARMAGUARD_OIDC_ISSUER=https://login.microsoftonline.com/<tenant-id>/v2.0
PHARMAGUARD_OIDC_CLIENT_ID=<client id>
# secret: use a protected external file / secret manager, NOT tracked .env
PHARMAGUARD_OIDC_CLIENT_SECRET=<from protected store>
PHARMAGUARD_OIDC_REDIRECT_URI=https://host/auth/oidc/callback
PHARMAGUARD_OIDC_ALLOWED_TENANT_ID=<tenant id>
PHARMAGUARD_OIDC_AUDIENCE=<client id>
```
Never commit real values. `PHARMAGUARD_OIDC_CLIENT_SECRET` is a `SecretStr` and is never logged.

## Link an external identity (admin action)
```powershell
$env:PHARMAGUARD_DATA_DIR = "$env:LOCALAPPDATA\PharmaGuardAI\pilot\data"
.\.venv\Scripts\python.exe scripts\link_external_identity.py --issuer "<issuer>" --subject "<sub>" --username qa.approver --role qa_approver
```
The subject is `(issuer, subject)`, never email alone. Duplicate subjects are rejected; disable with `--disable`.

## Tests
- `tests/regression/test_oidc.py` - token verification (12 passed against a local test IdP).
- `tests/regression/test_oidc_flow.py` - full BFF flow (14 passed): state, replay, PKCE mismatch, nonce mismatch, unlinked user, disabled, tenant, HttpOnly cookie, logout, expired session, frontend escalation ignored.

## Live acceptance (BLOCKED)
Run a real browser login against the Entra tenant when credentials exist:
1. Start the API with the settings above.
2. Open `http://127.0.0.1:8000/app` and click "Masuk dengan penyedia identitas (SSO)".
3. Authenticate, verify the redirect back and `/auth/me`.
4. Verify logout.

## Honest limits
- Real Entra login: **NOT MEASURED** (no tenant/credentials).
- No OpenID Conformance Suite certification.
- Pending-transaction store is in-process (single worker).
- No refresh tokens or server-side revocation list (session expires by TTL).
