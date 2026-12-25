# Phase 11 – Logout Failure Handling Remediation Report

## Original vulnerability

The Phase 11 security review found that `AuthContext.logout()` cleared browser
credentials in a `finally` block after every logout attempt and swallowed backend
errors. This could present logout as complete even when `POST /auth/logout`
failed, while a copied or retained token could remain usable on the server.

## Root cause

- `logout()` swallowed all `api.logout()` exceptions.
- Browser credentials were cleared regardless of the backend response.
- The UI did not distinguish confirmed revocation from failed revocation.
- Duplicate logout button clicks could issue repeated requests.
- Generic 401 logout handling could clear browser credentials through the API
  unauthorized handler before revocation was confirmed.

## Fix implemented

- Logout now requires an explicit backend response where `revoked === true`.
- Successful logout clears the access token and cached user and changes the UI
  to `unauthenticated`.
- Backend 4xx/5xx responses and unavailable-backend/timeout conditions preserve
  the browser credentials and active session state.
- The UI displays "Logout not confirmed" with a retry action.
- The warning states that the server-side token may remain valid until expiry.
- Duplicate logout requests are blocked with a local in-progress guard.
- `/auth/logout` is excluded from the generic 401 credential-clearing behavior
  so a logout 401 is not misreported as confirmed revocation.
- The backend logout endpoint and signed-token middleware remain unchanged.

## Behavior when the backend is unavailable

The browser remains logged in locally, credentials remain in `sessionStorage`,
and the UI shows a clear revocation-failure message. It also offers
"Retry server logout". Server revocation is never described as successful.

No credential or token value is included in the user-facing message or logs.

## Tests and actual results

Passed focused frontend tests:

- Explicit successful logout confirmation.
- Backend HTTP 500 logout response preserves credentials.
- Backend unavailable/logout network failure preserves credentials.
- Only `revoked: true` confirms logout.
- Failure text warns that revocation is unconfirmed.
- Existing invalid/expired 401 behavior remains covered.
- Existing manual credential cleanup behavior remains covered.

Frontend focused test suite: 21 passed, 0 failed.

Passed focused backend authentication tests:

- Revoked token reuse rejected.
- New login after logout succeeds.
- Revoked session remains rejected after application recreation.
- Invalid/tampered bearer tokens rejected.
- Missing bearer tokens rejected.

Frontend lint: passed.
Frontend production build: passed.
`git diff --check`: passed.

## Remaining limitations

- Live browser/network failure behavior may depend on browser tooling and a
  running backend.
- Server revocation persistence across a real MySQL restart and multiple workers
  remains separately dependent on applying and testing the MySQL migration.
- This fix does not clear credentials on logout failure because that could hide
  the possibility of a still-valid server-side token.
