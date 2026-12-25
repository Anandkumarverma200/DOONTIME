# Phase 11.6: Live Environment Verification

## Verification date

2026-12-24

## Scope and safety

This verification used the existing project, running MySQL 8.0 service, Vite
browser application, Flask startup, and automated regression suites. It did
not delete or recreate database objects or records, modify credentials or
authentication secrets, retrain models, or create persistent test records.

No live database workflow was attempted because the required MySQL application
user and password, and the authentication signing secret, were not configured
in the process.

## Completed tasks

1. Inspected the project structure, routes, authentication, dashboard,
   machine, reading, prediction, anomaly, maintenance, analytics, and
   frontend integration source.
2. Reviewed the Phase 11.1, 11.2, 11.3, 11.4, 11.5, and Phase 11 final audit
   reports.
3. Confirmed MySQL 8.0 service `MySQL80` is running.
4. Confirmed Flask startup fails safely with a masked missing-variable setup
   error rather than exposing credential values.
5. Ran the complete backend and ML regression suites.
6. Ran the frontend lint and production build.
7. Ran the focused frontend API/authentication and simulation scheduler tests.
8. Started Vite and loaded the React login application.
9. Verified the login page in-browser at 390 px, 768 px, and 1440 px with no
   horizontal overflow.
10. Verified direct protected-route navigation redirects unauthenticated users
    to `/login`.
11. Observed browser console and network evidence for the unavailable backend.
12. Created this report and updated the master project roadmap.

## Partially completed tasks

1. **Live MySQL verification**
   - MySQL 8.0 service presence and running state were verified.
   - Required application credentials and auth secret were not available.
   - No live schema, row, integrity, aggregate, pool, constraint, or transaction
     verification was performed.

2. **Admin login and authentication persistence**
   - The React login page rendered.
   - Automated token/session unit tests passed.
   - Actual browser login with a live database account was not possible.
   - Authentication persistence and logout could not be exercised against the
     live API.

3. **Authenticated browser modules**
   - Protected-route redirect behavior was verified.
   - Dashboard, machines/detail, readings/simulation, predictions/anomalies,
     maintenance transitions, analytics/CSV, and authenticated logout were
     not browser-verified because the backend could not start.

4. **Console and network verification**
   - Login-page browser rendering and 502 health failures were observed.
   - Backend startup failure is an environment block, not an application
     regression.
   - Authenticated module network traces remain unavailable.

## Failed tasks

No code or test failure occurred in the executable regression suites.

The following live tasks failed or could not start for environmental reasons:

- Flask startup without `DOONTIME_DB_USER` and `DOONTIME_DB_PASSWORD`.
- Live MySQL login and database query evidence.
- Live admin browser login.
- Live authenticated route and dashboard verification.
- Live persistent simulation and work-order transition verification.
- Live analytics SQL and CSV comparison.
- Live logout and unauthorized access traces behind an authenticated session.

## Actual test commands and results

| Command | Result |
| --- | --- |
| `python -m unittest discover -s backend/tests -v` | 45 passed |
| `python -m unittest discover -s ml_engine/tests -v` | 17 passed |
| `npm run lint` from `frontend` | Passed |
| `npm run build` from `frontend` | Passed; Vite 8.4.4 production build completed |
| `node --test tests/api.test.js tests/simulation-scheduler.test.js` from `frontend` | 16 passed, 0 failed |
| `git diff --check` | Passed |
| `python -m flask --app backend.app run --host 127.0.0.1 --port 5000` | Failed during startup: missing `DOONTIME_DB_USER` and `DOONTIME_DB_PASSWORD` |
| `Get-Service -Name *mysql*` | `MySQL80` was running |
| Vite browser visit to `/login` | Login page rendered; health request received HTTP 502 through the Vite proxy |

The backend and ML suites use in-memory and isolated test repositories unless
the test explicitly provides a live MySQL fixture. They are not evidence of
live MySQL persistence.

## Live MySQL verification evidence

- Windows MySQL service: `MySQL80`, status `Running`.
- Required process environment variables:
  - `DOONTIME_DB_USER`: not configured
  - `DOONTIME_DB_PASSWORD`: not configured
  - `DOONTIME_AUTH_SECRET`: not configured
- Flask did not start and no application database connection was attempted.
- No credentials, password values, tokens, or environment variable values were
  printed or stored.
- No live SQL query or persistent record operation was performed.

## Browser verification evidence

- React application: `http://127.0.0.1:5173/login`
- Login page title: `DO0NTIME · Industrial Intelligence`
- Login page displayed:
  - Work email and password fields
  - Sign-in control
  - `API unavailable · Check backend configuration`
- Browser console showed failed 502 health resource loads.
- Direct navigation to `/machines` resolved to `/login` for unauthenticated
  access.
- Viewport overflow results:
  - 390 px: `scrollWidth = 390`, no horizontal overflow
  - 768 px: `scrollWidth = 768`, no horizontal overflow
  - 1440 px: `scrollWidth = 1440`, no horizontal overflow

Authenticated browser values, network responses, persistence, and status
transitions were not verified.

## Remaining security concerns

1. Live secrets and database connectivity remain unconfigured in the current
   process; do not infer deployment readiness from unit test success.
2. Live MySQL pool exhaustion, real constraints, rollback durability, server
   timezone, CHECK enforcement, and concurrent transaction behavior remain
   unverified.
3. Server-side bearer-token logout/revocation is absent; copied valid tokens
   remain usable until expiry or account deactivation.
4. Failed-login logs include the submitted account identifier. Centralized
   logging policy should decide whether to minimize email identifiers.
5. Browser print-to-PDF remains client-generated, not server-generated.
6. Live TLS, reverse proxy, firewall, secret manager, throttling, monitoring,
   backups, and restricted database-account controls remain deployment
   configuration concerns, not verified controls.
7. Real-world ML calibration and anomaly ground truth remain limited to
   synthetic benchmark evidence.

## Outstanding Phase 11.2 findings

- Authenticated browser navigation across every page remains incomplete.
- Mobile navigation keyboard/focus behavior and all authenticated breakpoints
  need live browser verification.
- Live dashboard values were not compared to independent SQL counts.
- Machine detail, predictions, anomalies, maintenance, analytics, CSV download,
  and logout remain browser-incomplete.
- Machine update functionality is absent and 405; it was not introduced.

## Outstanding Phase 11.4 findings

- Live MySQL schema/data integrity was not compared with `schema.sql`.
- Real SQL aggregate counts, constraints, timestamps, pool behavior,
  concurrency, constraint violations, and rollback durability are unresolved.
- Live application-account and authentication-secret verification remains
  blocked.

## Outstanding Phase 11.5 findings

- Live database-backed end-to-end verification remains blocked.
- Authenticated React browser workflows remain incomplete.
- Live reading/prediction/anomaly/work-order persistence and status transitions
  were not exercised with MySQL.
- The previous in-memory API/ML workflow remains valid evidence only for
  isolated application behavior.

## Master project roadmap status

| Phase | Status | Evidence |
| --- | --- | --- |
| 1–10 | Implemented | Existing project and prior phase reports |
| 11.1 Database and integration audit | Complete | Backend fixes and isolated audit coverage |
| 11.2 Frontend audit | Partial | Fixes and unit/build evidence complete; live authenticated browser incomplete |
| 11.3 Machine-learning audit | Complete | 17 ML tests, artifact audit, reproducible metrics |
| 11.4 Database/security audit | Partial | Static review and 45 backend tests; live MySQL incomplete |
| 11.5 End-to-end testing | Partial | In-memory API/ML evidence; live browser/MySQL incomplete |
| 11.6 Live environment verification | Partial | Live environment block documented; login/viewport/route smoke evidence complete |
| Phase 12 | Not started | Not planned or implemented in this phase |

## Final Phase 11 readiness assessment

**Overall status: PARTIAL / NOT PRODUCTION READY.**

Automated backend, ML, frontend lint/build, and focused frontend checks pass.
The React login page and protected-route redirect behave safely in the browser,
and the login layout has no horizontal overflow at the requested widths.

Phase 11 cannot be marked complete or deployment-ready because live MySQL
connectivity, real account login, database persistence, authenticated browser
flows, live dashboard comparisons, CSV export through the browser, maintenance
status transitions, logout, and live transaction evidence were not available
without private environment configuration.
