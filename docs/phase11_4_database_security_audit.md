# Phase 11.4: Database and Security Audit

## Scope and environment

Reviewed the declared MySQL schema, repository adapters, configuration, authentication, API routes, route tests, CI settings, and deployment guidance. The MySQL 8.0 Windows service and `mysql.exe` are present, but this process has none of the required `DOONTIME_DB_USER`, `DOONTIME_DB_PASSWORD`, or `DOONTIME_AUTH_SECRET` settings. Calling the application factory therefore stops before database construction with a missing-configuration error. No credentials were requested or displayed.

No `.env` file is tracked; `.gitignore` excludes `.env`, `.env.*`, and `backend/.env`. Production Python source uses environment-backed configuration rather than literal credentials. The `DOONTIME_ALLOWED_ORIGINS` default is empty (no cross-origin browser access); origins are matched explicitly when configured.

**Live database limitation:** No connection was attempted with guessed credentials. Consequently, actual MySQL tables, indexes, rows, data integrity, transaction/constraint behavior, and SQL aggregate counts were not inspected. The findings below about schema are from `backend/database/schema.sql`, not a claim about a live database.

## Declared schema and relationships

All six declared tables use InnoDB. The DDL defines:

| Table | Keys, constraints, and relationships |
| --- | --- |
| `users` | `user_id` primary key; unique, non-null email; non-null password hash, role enum, active flag, and millisecond timestamps. |
| `machines` | `machine_id` primary key; non-null name and created/updated timestamps. |
| `sensor_readings` | `reading_id` primary key; non-null machine FK with update-cascade/delete-restrict; product type and data-source enums; non-null decimal sensor fields; `(machine_id, recorded_at)` index. |
| `predictions` | `prediction_id` primary key; non-null reading FK; risk-category enum; score check [0,1]; created-time index. A reading is not uniquely constrained to one prediction. |
| `anomalies` | `anomaly_id` primary key; unique, non-null reading FK (at most one anomaly row per reading); non-null score, boolean, severity enum, JSON flags, action, and detected timestamp; detected-time index. |
| `maintenance_work_orders` | `work_order_id` primary key; non-null machine FK; optional unique prediction FK; risk/status enums; probability check [0,1]; status/created-time index and timestamps. |

The DDL uses `DATETIME(3)` defaults and `ON UPDATE` timestamps. The MySQL repository sets each checked-out session to UTC, so server-generated timestamps are intended to be UTC; serialization appends `Z`. Actual server timezone, schema version, enforcement of CHECK constraints, and stored timestamp consistency remain unverified.

There is no database unique constraint for “one unresolved work order per machine.” The active reading-analysis transaction serializes per machine with `SELECT ... FOR UPDATE`, checks unresolved orders, and commits the reading, prediction, anomaly, and optional work order together. The secondary `add_work_order` repository method previously performed its check and insert separately; it now locks the parent machine and performs the check/insert in one transaction. Its unresolved-order and rollback paths have focused tests. Production concurrency behavior still requires a live MySQL test.

## Repository and SQL security

- Repository value inputs use `%s` parameters. Optional SQL fragments in list queries are selected from fixed internal strings; user-supplied machine IDs and limits remain bound values.
- `_insert` and `_write` commit successful writes and roll back connector errors. `record_analysis_transaction` also rolls back connector and other exceptions, then closes its cursor and pooled connection.
- Query and write methods close cursors/connections in `finally`. Pool acquisition uses a unique pool name, session reset, configurable size (1–32, default 5), and a five-second connection timeout.
- Duplicate-key inserts return `False`; other integrity/connector failures propagate. Pool exhaustion and query failures are not silently converted to success. The Flask generic error handler returns a generic 500 response; health probes return 503 when `ping()` fails.
- Automated repository tests use fakes, not a MySQL server. Connection pool exhaustion, real constraint violations, and real rollback durability were not exercised against MySQL.

## Authentication, authorization, and API

- Password creation/verification uses Werkzeug password-hash helpers; the active environment produced a salted `scrypt:32768:8:1` hash. Plaintext passwords are not stored or included in public user responses. Login validates password length, verifies a dummy hash for unknown users, returns uniform invalid-credential errors, and checks active status.
- Bearer tokens are signed with `itsdangerous`, enforce configured expiration, and re-check the active database user for each request. `DOONTIME_AUTH_SECRET` is required and must be at least 32 bytes; token TTL is bounded to 60–86,400 seconds.
- Login and health are public. Other routes require authentication. User creation is admin-only and creates operators only; operators cannot create users. Machine, readings, prediction/anomaly, analytics, report, and work-order routes are authenticated. Existing API tests cover unauthorized, invalid/expired token, inactive-user, and admin/operator cases.
- Client logout clears session storage. There is no server-side logout/revocation endpoint; a copied token remains valid until expiry or user deactivation.
- Work-order status enum values are checked in storage and service-layer transitions are restricted to `pending -> in_progress -> completed`. Both admin and operator roles can update work orders; there is no finer-grained maintenance permission.
- JSON object shape, unknown fields, machine IDs, reading types/source, finite numeric sensors, and list limits are validated. API errors use a consistent JSON envelope; unhandled exceptions are logged server-side and returned as generic 500 errors. No SQL exception detail is intentionally returned to clients.
- The route set has no machine-update endpoint. A `PUT` to a machine detail returns 405; editing machine metadata is not currently supported.

## Configuration and security findings

**Fixed:** `MaintenanceConfig.from_env` accepted `nan`, because range comparisons do not reject NaN. This could cause a non-finite work-order threshold to produce unexpected order creation. It now rejects all non-finite values as well as out-of-range values; a regression test covers `nan`, `inf`, and `-inf`.

No SQL injection path or hardcoded production credential was found in the inspected code. Failed-login warnings include the submitted email address in server logs; they do not include passwords or tokens, and the client error is generic. Consider minimizing account identifiers in centralized logs according to the deployment’s privacy policy.

The module’s direct Flask entry point binds localhost with debug disabled. Deployment guidance recommends Waitress for local production-style serving and calls out TLS, reverse proxy, firewall, managed secrets, throttling, logging, backups, and a restricted DB account before public deployment. This is guidance, not evidence that those protections are configured in a deployed environment.

## Automated checks and changes

- `python -m unittest discover -s backend/tests -v` — **45 passed**.
- `python -m unittest discover -s ml_engine/tests -v` — **17 passed**.
- `node --test tests\\api.test.js tests\\simulation-scheduler.test.js` (from `frontend`) — **16 passed**.
- `npm run lint` — passed.
- `npm run build` — passed.
- `git diff --check` — passed.

Changes made in this phase:

- Reject non-finite maintenance thresholds in `backend/config.py`.
- Make legacy MySQL work-order creation lock/check/insert transactional in `backend/database/mysql_repository.py`.
- Add focused regression tests for those changes and repository rollback/connection cleanup.

Both edited production files were backed up to the session files directory before editing. No database, table, existing record, model, or frontend file was modified.

## Phase 11.4 status

**PARTIAL** — Static schema/security review, isolated tests, and narrow fixes are complete. Actual MySQL schema/data inspection and live connection/constraint/transaction verification remain blocked by absent DB configuration.
