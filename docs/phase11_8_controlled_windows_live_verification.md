# Phase 11.8: Controlled Windows Live Verification

## Verification date

2026-12-24

## Scope

Phase 11.8 consolidates the controlled Windows live verification evidence from
the existing DO0NTIME environment. It is an evidence and closure phase only.
No database records, database objects, production code, credentials, secrets,
authentication files, or model artifacts were modified.

No database records were deleted or reset, and no existing audit report or
untracked evidence was removed.

## Verified Windows live environment

The following controlled Windows environment checks were verified:

- MySQL80 Windows service: running.
- Flask backend: started successfully.
- API health: database connected.
- API health storage mode: MySQL storage.
- API health ML integration: integrated.
- React/Vite frontend: started successfully.
- Admin login: successful.
- Dashboard: displayed correct live database metrics.
- Machine monitoring: verified with the existing machine record.
- Stored sensor readings: verified.
- Failure prediction page: 5 records.
- Anomaly detection page: 5 records.
- Maintenance page: 2 work orders.
- Analytics page: verified.
- CSV export: downloaded successfully and contents were checked.
- Logout: redirected to `/login`.
- Opening `/machines` after logout: redirected to `/login`.
- Authenticated dashboard refresh: dashboard remained accessible.

## Live MySQL integrity evidence

The live database verification confirmed:

- Six expected MySQL tables:
  - `users`
  - `machines`
  - `sensor_readings`
  - `predictions`
  - `anomalies`
  - `maintenance_work_orders`
- Record counts:
  - users: 1
  - machines: 1
  - readings: 5
  - predictions: 5
  - anomalies: 5
  - work orders: 2
- Duplicate machine IDs: 0
- Orphaned records across the five checked foreign-key relationships: 0
- Work-order statuses:
  - pending: 1
  - completed: 1

The live evidence covers database storage, entity counts, duplicate detection,
and foreign-key integrity for the five relationships checked.

## Browser evidence

Actual browser verification covered:

- React/Vite startup.
- Admin login.
- Live dashboard rendering.
- Authenticated dashboard refresh.
- Machine monitoring and sensor-reading display.
- Five failure-prediction records.
- Five anomaly records.
- Two maintenance work orders.
- Analytics rendering.
- CSV download and content validation.
- Logout redirect.
- Post-logout protected-route redirect.

The live browser evidence should be distinguished from automated frontend
tests, source inspection, and in-memory API tests.

## Automated repository transaction evidence

Eight existing MySQL repository unittest cases were executed:

```powershell
python -m unittest -v backend.tests.test_mysql_repository backend.tests.test_mysql_repository_audit
```

Result:

- 8 tests run
- 0 failures
- 0 errors

These tests use fake or simulated MySQL connections. They verify SQL statements,
machine locking statements, commit/rollback calls, duplicate unresolved-order
handling, and connection cleanup, but they do not constitute real concurrent
MySQL execution.

## Limitations

1. Real concurrent MySQL transaction testing was not performed.
2. Existing automated transaction tests use fake or simulated connections.
3. Server-side bearer-token revocation remains an outstanding security concern.
   Client logout clears session storage, but a copied valid bearer token remains
   usable until expiration or account deactivation.
4. Machine update functionality remains unsupported. There is no working
   machine metadata update route or UI workflow.
5. Production deployment controls are not fully verified, including live TLS,
   reverse proxy, firewall, secret management, throttling, centralized
   monitoring, backups, and restricted production database-account controls.
6. Browser evidence was recorded for the controlled Windows environment; it does
   not replace ongoing production monitoring or real-world ML validation.

## Closure decision

**PHASE 11.8 STATUS: COMPLETE WITH DOCUMENTED LIMITATIONS**

Phase 11.8 is complete because the controlled Windows live environment,
authenticated browser workflows, live MySQL data integrity, analytics/CSV
export, logout/security redirect, and automated transaction coverage requested
for this phase have been recorded.

The limitations are preserved explicitly and are not hidden as false passes.

**Entire Phase 11 status: NOT COMPLETE**

Phase 11.8 completes a controlled live verification step, but the remaining
concurrency, server-side revocation, machine-update, and production-control
gaps prevent an entire-Phase 11 or production-ready closure.

## Master roadmap update

| Roadmap item | Status |
| --- | --- |
| 11.1 Database and integration audit | Implementation and isolated verification complete; live concurrency remains separate |
| 11.2 Frontend audit | Partially complete; live browser evidence improved in 11.8 |
| 11.3 ML audit | Complete |
| 11.4 Database/security audit | Partially complete; live integrity evidence improved in 11.8 |
| 11.5 End-to-end testing | Partially complete; controlled live browser/API evidence improved in 11.8 |
| 11.6 Live environment verification | Controlled live evidence complete; environment and production limits preserved |
| 11.7 Final closure | Partial/remediation required; evidence consolidated |
| 11.8 Controlled Windows live verification | **Complete with documented limitations** |
| Entire Phase 11 | **Not complete** |
| Phase 12 | **Not started** |
