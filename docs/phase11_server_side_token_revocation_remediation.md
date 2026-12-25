# Phase 11 – Server-Side Token Revocation Remediation Report

## Original security issue

The Phase 11 audit identified that logout was browser-only: it cleared the
frontend stored bearer token, but a copied valid bearer token remained usable
until expiration or account deactivation.

## Existing authentication architecture

- Authentication used signed `URLSafeTimedSerializer` bearer tokens, not JWT.
- The token payload identified the user with `sub`.
- Login issued a bearer token and returned a public user object.
- `/auth/me` and protected routes verified the signature, age, active account,
  and bearer format on every request.
- Tokens were stored in frontend `sessionStorage`.
- Frontend `401` handling cleared credentials and redirected the session.
- MySQL remains the production repository; in-memory storage is used for
  isolated tests and is explicitly non-persistent.

## Chosen revocation design

Each newly issued token now contains a random `jti`, `iat`, and `exp`. The
authentication middleware resolves the signed token, verifies signature,
expiration, account status, and the server-side revocation table. Logout inserts
the SHA-256 hash of the `jti` into `revoked_tokens`; the raw bearer token and JTI
are never stored or logged.

The MySQL table gives persistence across backend restarts and is shared by
multiple backend workers. It is an additive denylist rather than a replacement
for the existing signed-token validation. Expired/invalid tokens are rejected
before any revocation lookup. New logins receive new random JTIs and remain
usable independently of previous revocations.

## Files changed

- `backend/services/auth_service.py`
- `backend/routes/v1.py`
- `backend/services/repository.py`
- `backend/database/mysql_repository.py`
- `backend/database/schema.sql`
- `backend/database/migrations/20261225_add_revoked_tokens.sql`
- `backend/tests/test_api.py`
- `frontend/src/services/api.js`
- `frontend/src/context/AuthContext.jsx`
- `frontend/tests/api.test.js`
- `README.md`
- `docs/phase11_server_side_token_revocation_remediation.md`

## Database migration requirements

A separate additive MySQL migration is required:

`backend/database/migrations/20261225_add_revoked_tokens.sql`

It creates `revoked_tokens` only and does not change, truncate, or delete any
existing table or record. It was not applied to any existing database. New
installations should include the matching table from `schema.sql`.

Existing browser tokens issued before this change do not contain `jti` and are
invalidated after deployment. A new login is required.

## Tests executed and actual results

### Focused backend tests

Passed:

- Successful login and authenticated `/auth/me`
- Logout and immediate reuse rejection
- New login and independent usable session
- Revoked session remains rejected after application recreation
- Expired-token rejection
- Invalid/tampered-token rejection
- Admin can create operators; operator is denied

### Regression suites

- Backend suite: 46 tests passed.
- ML suite: 17 tests passed.
- Frontend focused Node tests: 17 tests passed.
- Frontend lint: passed.
- Frontend production build: passed.
- `git diff --check`: passed.

### Not executed

- Real MySQL migration and live database revocation persistence.
- Live multi-worker process verification.
- Live browser logout against a real production database.

These remain unavailable because no live database credentials or deployed
environment were used.

## Existing functionality

- Login, current-user lookup, protected routes, role checks, and operator
  creation retain their existing behavior.
- Admin and operator authorization tests pass.
- ML and maintenance APIs remain unchanged.
- No passwords, signing secrets, database credentials, models, or production
  deployment settings were modified.
- No migration was applied to an existing database.

## Remaining limitations

- Revocation requires the `revoked_tokens` migration to exist in the production
  MySQL database.
- Live MySQL persistence and live multiple-worker behavior are not verified in
  this session.
- The database table grows until expired rows are manually/operationally
  cleaned; no automatic purge job was added.
- If the frontend logout request cannot reach the backend, browser credentials
  are cleared but server revocation cannot be guaranteed. A reachable backend
  logout request is the normal revocation path.
- Old pre-remediation browser tokens require re-login.
- No live browser or deployment verification was performed.

## Verification status

**PARTIALLY COMPLETE**: The remediation is implemented and fully covered by
isolated backend/frontend tests, but live MySQL migration, restart, worker,
and browser persistence evidence remains outstanding.
