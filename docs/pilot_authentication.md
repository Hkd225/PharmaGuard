# Pilot Authentication (local accounts)

The pilot mode uses server-side authenticated identities. The role always comes
from the user record in the database, never from a request header or body.

## How it works
1. An administrator creates a local account (password hashed with scrypt).
2. The user signs in at the dashboard (pilot mode) or via `POST /auth/login`.
3. The API returns a short-lived HS256 bearer token (`PHARMAGUARD_AUTH_TOKEN_TTL_SECONDS`, default 3600).
4. Every request validates signature, issuer and expiry; the role is read from the token issued from the DB record.

Passwords are never stored in plain text. Unknown, disabled and wrong-password
accounts return the same generic error (no user enumeration), and an scrypt
comparison is always performed (timing).

## Configuration
```powershell
$env:PHARMAGUARD_AUTH_MODE = "token"
$env:PHARMAGUARD_AUTH_SECRET = "<long random secret - never committed>"
$env:PHARMAGUARD_AUTH_ISSUER = "pharmaguard"
$env:PHARMAGUARD_DATA_DIR = "$env:LOCALAPPDATA\PharmaGuardAI\pilot\data"
```

## Create an account
```powershell
$env:PHARMAGUARD_DATA_DIR = "$env:LOCALAPPDATA\PharmaGuardAI\pilot\data"
.\.venv\Scripts\python.exe scripts\create_local_user.py --username qa.approver --role qa_approver
# password diminta secara interaktif (tidak muncul di argv/history)
```
The script refuses the production database path unless `--allow-production`
is passed explicitly.

## Limits (honest)
- No OIDC/JWKS provider integration (R01 remains integration-ready).
- No server-side token revocation list; tokens expire by TTL.
- No account lockout/rate limiting yet.
- No password-change / MFA flow yet.

## OIDC (optional, provider-neutral)
Set `PHARMAGUARD_AUTH_MODE=oidc` plus `PHARMAGUARD_OIDC_ISSUER`, `PHARMAGUARD_OIDC_AUDIENCE`, `PHARMAGUARD_OIDC_ROLE_CLAIM`, `PHARMAGUARD_OIDC_ROLE_MAP` (JSON external->internal role) and install the extra (`pip install -e .[oidc]`).

Implemented: discovery, JWKS cache with key-rotation refresh, RS256 allowlist, issuer/audience/exp/nbf/iat/sub validation, server-side role mapping. Tested against a controlled local test IdP (12 tests). **A real external identity provider is not configured**, so real-provider integration remains NOT MEASURED.
## OIDC BFF login (implemented)
With `PHARMAGUARD_AUTH_MODE=oidc`, the dashboard offers "Masuk dengan penyedia identitas (SSO)": `/auth/oidc/login` -> external IdP -> `/auth/oidc/callback` -> HttpOnly session cookie. External identities must be linked explicitly (`scripts/link_external_identity.py`); roles come from the linked record. Setup: `docs/oidc_external_provider_setup.md`. Real external provider: NOT CONFIGURED.