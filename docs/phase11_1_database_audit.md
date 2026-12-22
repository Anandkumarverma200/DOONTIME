# Phase 11.1: Database and End-to-End Integration Audit

## Audit scope

This report audits the existing implementation across:

- Python and MySQL configuration
- MySQL connection pooling
- Admin/operator authentication
- Bearer tokens
- Machine and reading APIs
- Random Forest and Isolation Forest inference
- Prediction/anomaly persistence
- Automatic work-order creation and status updates
- Analytics and report exports
- Frontend/API integration

No tables, records, models, credentials, or documentation were deleted.

## Environment baseline

The current PowerShell session was audited without reading or printing credential values.

- MySQL 8.0 service: running
- `mysql.exe`: available
- `DOONTIME_DB_HOST`: not set
- `DOONTIME_DB_PORT`: not set
- `DOONTIME_DB_NAME`: not set
- `DOONTIME_DB_USER`: not set
- `DOONTIME_DB_PASSWORD`: not set
- `DOONTIME_AUTH_SECRET`: not set
- `DOONTIME_WORK_ORDER_THRESHOLD`: not set

As a result, real MySQL connectivity, the 1045 case, and end-to-end persistence could not be reproduced in the current session. Backend unit tests do not use real credentials and pass independently.

## Confirmed first issue

**Admin bootstrap exposed a raw MySQL connector exception for authentication failures.**

`python -m backend.create_admin` constructed `MySQLRepository` and called `count_users()`. Error 1045 could escape with connector details instead of an explicit, masked application-level setup error.

The bootstrap now:

- Converts MySQL error 1045 into a setup-oriented runtime error.
- Lists the relevant environment/account checks without printing credentials.
- Converts other MySQL connection failures into a similarly masked runtime error.
- Preserves configuration `RuntimeError` messages without a second wrapper.

## Confirmed bugs and risks

1. **Raw 1045 bootstrap error**
   - Location: `backend/create_admin.py`
   - Effect: unclear remediation for a failed application-account login
   - Status: fixed in this pass

2. **End-to-end status is blocked by absent environment configuration**
   - Locations: `backend/config.py`, `backend/app.py`, `backend/create_admin.py`
   - Effect: Flask startup and admin creation cannot connect until all required variables are set
   - Status: documented setup blocker, not a code defect

3. **Work-order status transitions are not constrained to a lifecycle**
   - Location: `backend/services/maintenance_service.py`, `backend/routes/v1.py`
   - Effect: a completed work order can be changed back to pending or in-progress
   - Severity: high
   - Status: fixed in this pass
   - Validated transitions are only `pending -> in_progress` and `in-progress -> completed`
  - The backend now rejects invalid statuses with `invalid_status`
  - The backend now rejects invalid lifecycle changes with `invalid_transition`
  - Missing work orders return `work_order_not_found`
  - Work-order PATCH routes require a valid bearer token

4. **MySQL duplicate prevention has a race window**
   - Location: `MySQLRepository.add_work_order`
   - Effect: concurrent requests can both pass the unresolved-work-order check before either insert commits
   - Severity: high

5. **Sensor-reading, prediction, anomaly, and work-order writes are not atomic**
   - Location: `backend/services/machine_service.py`, repository implementations
   - Effect: a later failure can leave a reading without all associated result records
   - Severity: medium/high

6. **Global analytics reading count is capped per machine**
   - Location: `analytics_summary()` in `backend/routes/v1.py`
   - Effect at audit time: machines with more than 500 readings contributed only 500 observations to the summary
   - Severity: medium
   - Status: fixed in the Phase 11.2 dashboard remediation. Aggregate totals now use exact repository counts; the dashboard preview returns the latest stored reading per machine.

7. **MySQL repository test coverage is a fake-adapter test**
   - Location: `backend/tests/test_mysql_repository.py`
   - Effect: parameterized SQL is checked, but a real server/account/schema cannot be validated
   - Severity: medium

8. **Anomaly and prediction global result SQL lacks explicit machine access filtering**
   - Location: repository list methods
   - Effect: all authenticated operators can read global model outputs; role behavior should be deliberate
   - Severity: product-policy risk

9. **CSV export is based on in-memory result formatting**
   - Location: `maintenance_csv_report`
   - Effect: CSV field values should be checked against MySQL `Decimal` serialization and production encoding
   - Severity: low/medium

10. **Frontend print-to-PDF is browser-generated**
   - Location: `frontend/src/pages/AnalyticsPage.jsx`
   - Effect: this is not a server-generated PDF and must remain labelled accordingly
   - Severity: low

## Phase 11.1 lifecycle verification

The maintenance lifecycle fix was verified with:

- Pending to in-progress: passes
- In-progress to completed: passes
- Pending directly to completed: rejected
- Completed to in-progress or pending: rejected
- Unknown status: rejected
- Missing work order: returns 404
- Unauthenticated work-order update: returns 401

The complete backend suite passed with 28 tests after this lifecycle fix.

## Integration checks confirmed from code

- Machine and sensor routes require authentication.
- Sensor values are numeric and finite.
- Unknown reading and machine fields are rejected.
- Reading source is restricted to `simulated` or `sensor`.
- Prediction and anomaly inference runs after reading ingestion.
- Prediction/anomaly IDs and reading IDs are persisted.
- Work-order threshold is environment-configurable.
- Duplicate unresolved work orders are checked by the application and MySQL schema references prediction IDs.
- MySQL uses parameterized SQL for repository operations.
- Bearer tokens reload the active user on each request.
- Frontend stores the bearer token in `sessionStorage` and handles 401 responses.
- Frontend API calls match the existing Flask route prefix.

## Baseline verification

Backend unit/API tests: 24 passed after the 1045 handling change.
Frontend lint/build: previously passing.

Real MySQL verification remains blocked until the following are configured in the same process:

- database host and port
- database name
- application username
- application password
- stable authentication signing secret
