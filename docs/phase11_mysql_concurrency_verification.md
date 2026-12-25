# Phase 11 - MySQL and Concurrency Verification Report

## Scope and safety

The live verification was prepared for the isolated database
`doontime_phase11_test`. The existing `doontime` database was not queried for
write testing and was not modified. No table was dropped or truncated, no existing
record was deleted, and no existing migration was applied.

MySQL 8.0 was running, but no `DOONTIME_DB_*` or authentication environment
variables were available to this process. A passwordless local `root` connection
was denied by MySQL error 1045. Live MySQL access therefore remains blocked until
an approved test account and credentials are available in the execution
environment.

## Migration safety fix

[20261225_add_revoked_tokens.sql](../backend/database/migrations/20261225_add_revoked_tokens.sql)
previously contained `USE doontime`, which could accidentally target the existing
database. The fixed migration no longer changes databases. The caller must first
select `doontime_phase11_test` explicitly.

The migration remains additive and creates only `revoked_tokens`.

## Migration structure verified statically

- Primary key: `token_id CHAR(64)`
- Revocation metadata: `user_id CHAR(36)`
- Revocation timestamp: `revoked_at DATETIME(3)`, default current UTC-neutral
  timestamp behavior
- Expiry timestamp: `expires_at DATETIME(3)`, `NOT NULL`
- Index: `idx_revoked_tokens_expires_at`
- Engine: `InnoDB`
- No foreign key is defined by the current migration or [schema.sql](../backend/database/schema.sql).
  Invalid `user_id` values can therefore be stored unless application validation
  is added; they were not rejected by schema constraints.

The migration does not store a raw bearer token. Only the application-derived
SHA-256 hash of `jti` is stored as `token_id`.

## Repository behavior inspected

- `MySQLRepository.revoke_token` commits an `INSERT ... ON DUPLICATE KEY UPDATE`.
- `MySQLRepository.is_token_revoked` performs a primary-key lookup.
- Work-order creation locks the machine row and locks unresolved work orders.
- Atomic reading/prediction/anomaly/work-order writes use one transaction,
  commit on success, and rollback on database or general exceptions.

## MySQL repository tests

Command:

`python -m unittest discover -s backend/tests -p "test_mysql_repository*.py" -v`

Result: 8 tests passed.

These tests use fake or simulated MySQL connections. They verify SQL shape,
bound parameters, commit/rollback calls, machine locking, and duplicate
work-order prevention, but do not prove a live MySQL server behavior.

## Read-only integrity queries prepared

These queries must run against `doontime_phase11_test` only:

```sql
SELECT COUNT(*) AS orphan_sensor_readings
FROM sensor_readings sr
LEFT JOIN machines m ON m.machine_id = sr.machine_id
WHERE m.machine_id IS NULL;

SELECT COUNT(*) AS orphan_predictions
FROM predictions p
LEFT JOIN sensor_readings sr ON sr.reading_id = p.reading_id
WHERE sr.reading_id IS NULL;

SELECT COUNT(*) AS orphan_anomalies
FROM anomalies a
LEFT JOIN sensor_readings sr ON sr.reading_id = a.reading_id
WHERE sr.reading_id IS NULL;

SELECT COUNT(*) AS orphan_work_orders
FROM maintenance_work_orders w
LEFT JOIN machines m ON m.machine_id = w.machine_id
WHERE m.machine_id IS NULL;

SELECT COUNT(*) AS orphan_work_order_predictions
FROM maintenance_work_orders w
LEFT JOIN predictions p ON p.prediction_id = w.prediction_id
WHERE w.prediction_id IS NOT NULL AND p.prediction_id IS NULL;

SELECT COUNT(*) AS duplicate_machine_ids
FROM (
  SELECT machine_id
  FROM machines
  GROUP BY machine_id
  HAVING COUNT(*) > 1
) duplicates;
```

No live result was produced because the isolated database could not be opened.

## Revocation persistence status

Not live-verified:

- Isolated database creation.
- Migration execution.
- Table metadata, primary key, and index.
- Duplicate revocation insertion.
- Raw-token non-storage.
- Cross-connection revocation lookup.
- Flask restart persistence.
- Separate Flask application instances.
- Operating-system processes or actual multiple backend workers.

## Work-order concurrency status

Not live-verified:

- Concurrent unresolved work-order creation for one machine/prediction.
- Concurrent operations for different machines.
- Failed-insert rollback against a real server.
- Duplicate prevention under concurrent real transactions.
- Separate database connection consistency.

## Safe retention strategy

The existing migration has no purge mechanism. A later administrator-only cleanup
job should delete rows where `expires_at < CURRENT_TIMESTAMP(3) - INTERVAL 1 DAY`.
The grace period reduces risk from clocks and already-issued sessions. Cleanup
must be executed only against the intended database and should run during a
low-impact maintenance window.

## Overall status

**PARTIALLY COMPLETE / BLOCKED for live MySQL verification**

Code and fake-adapter transaction coverage are present, but live MySQL
credentials and a permitted isolated test database are required for the remaining
acceptance evidence.
