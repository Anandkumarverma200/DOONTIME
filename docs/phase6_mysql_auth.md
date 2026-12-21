# Phase 6: MySQL and Authentication

## What this phase adds

- MySQL 8 schema for `users`, `machines`, `sensor_readings`, `predictions`, `anomalies`, and `maintenance_work_orders`.
- A pooled `MySQLRepository` used by the Flask app by default. There is no silent fallback to in-memory storage.
- Scrypt password hashes, signed expiring bearer tokens, active-user checks on authenticated requests, and admin-only operator provisioning.
- Environment-based database and signing-key configuration. Credentials and signing secrets are never included in the repository.

The in-memory repository remains only for isolated unit tests. Do not expose the API until it is configured with MySQL credentials and a strong signing secret.

## Database design

The schema is in [`backend/database/schema.sql`](../backend/database/schema.sql). All tables use InnoDB. The design includes foreign keys from readings to machines, predictions/anomalies to readings, and work orders to machines and predictions. It includes unique IDs, timestamps, indexes for machine history/status lookup, enumerated status/source/category values, and range checks for prediction/work-order scores.

`maintenance_work_orders.prediction_id` is unique when populated, preventing multiple work orders for the same prediction. The column is nullable for cases without a prediction reference.

The schema creates and selects the `doontime` database. Run it with a MySQL administrative account, then use a separate restricted application account for the Flask service. Re-running `CREATE TABLE IF NOT EXISTS` does not migrate an existing schema; use explicit versioned migrations for future changes.

## Install and initialize MySQL (Windows PowerShell)

From the project root, install the backend packages:

```powershell
python -m pip install -r backend/requirements.txt
```

Apply the schema using the MySQL administrator account. The password is prompted interactively:

```powershell
& $env:ComSpec /c 'mysql -u root -p < backend\database\schema.sql'
```

Create a dedicated database account in a separate MySQL administrative session. Replace the sample password locally; do not commit a real password:

```sql
CREATE USER 'doontime_app'@'127.0.0.1'
  IDENTIFIED BY 'REPLACE_WITH_A_UNIQUE_STRONG_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON doontime.*
  TO 'doontime_app'@'127.0.0.1';
```

The application account has no schema-management privileges. The runtime defaults are host `127.0.0.1`, port `3306`, database `doontime`, and pool size `5`.

## Configure secrets without putting them in source

Set these values in the PowerShell window that will create the administrator and run Flask. The password prompt is hidden; the password is placed only in the current process environment:

```powershell
$env:DOONTIME_DB_HOST = '127.0.0.1'
$env:DOONTIME_DB_PORT = '3306'
$env:DOONTIME_DB_NAME = 'doontime'
$env:DOONTIME_DB_USER = 'doontime_app'
$securePassword = Read-Host 'MySQL application password' -AsSecureString
$passwordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try {
    $env:DOONTIME_DB_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($passwordPointer)
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($passwordPointer)
}
$env:DOONTIME_AUTH_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"
```

`DOONTIME_AUTH_SECRET` must be at least 32 bytes. Keep it stable between restarts so issued tokens remain verifiable; store it in an approved local secret manager for ongoing use. `DOONTIME_TOKEN_TTL_SECONDS` is optional and defaults to 3600, with a permitted range of 60–86400 seconds.

## Create the first admin and start the API

The bootstrap command prompts for the admin email and password without echoing the password. It refuses to run if the users table is non-empty:

```powershell
python -m backend.create_admin
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
```

The API health check verifies the MySQL connection. Protected routes require an `Authorization: Bearer <token>` header. Login returns a signed token; the API reloads the user from MySQL on each authenticated request, so inactive/deleted accounts cannot continue using an otherwise valid token.

Example in a second PowerShell window:

```powershell
$login = Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:5000/api/v1/auth/login `
  -ContentType 'application/json' `
  -Body '{"email":"admin@example.com","password":"enter-the-admin-password"}'
$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod -Method Get `
  -Uri http://127.0.0.1:5000/api/v1/machines `
  -Headers $headers
```

An admin can create operator accounts with `POST /api/v1/users`. Public registration is not enabled.

## Tests and verification

Run backend API/authentication/MySQL-adapter unit tests:

```powershell
python -m unittest discover -s backend/tests -v
```

The MySQL adapter unit tests use a fake connection to verify parameterized SQL, UTC handling, and repository behavior. They do **not** substitute for running the schema against your local server. The local MySQL service was found running during development, but database credentials were not configured in the environment, so a real connection/schema smoke test could not be completed here. After configuring the environment above, verify:

```powershell
python -m backend.create_admin
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
Invoke-RestMethod http://127.0.0.1:5000/api/v1/health
```

## Security and next steps

- Passwords are never stored or returned in plaintext; the database stores Werkzeug scrypt hashes.
- Tokens are signed, expire, and require an active matching database user on each request.
- Database credentials and token-signing keys are read from environment variables, not source files.
- The development server is bound to localhost. Use a production WSGI server, TLS, managed secrets, request throttling, and operational monitoring before network deployment.
- Phase 8 will connect sensor readings to the existing ML modules. Work-order lifecycle and automatic generation remain later work.
