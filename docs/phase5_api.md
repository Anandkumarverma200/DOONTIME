# Phase 5: Flask REST API

## What this phase adds

The Flask application exposes a versioned API for registering machines and receiving validated sensor readings. The `create_app` factory accepts a repository implementation so persistence can be tested independently of Flask.

Phase 5 originally used process-local in-memory storage. Phase 6 replaces that runtime default with MySQL and adds signed bearer-token authentication. The in-memory repository is now available only when explicitly injected by tests; it is not a runtime fallback.

No predictions or anomaly results are returned in this phase. Model integration is deferred; the health endpoint explicitly reports this.

## Technology and request flow

- **Flask** creates the application, parses JSON requests, routes HTTP methods, and returns JSON responses.
- **Routes** parse request parameters and delegate operations to the service layer.
- **Services** validate machine and sensor payloads and construct response records.
- **MySQL repository** stores accepted records persistently. The in-memory repository remains available for isolated tests.

Example flow: a client registers a machine with `POST /api/v1/machines`; it submits a reading to `POST /api/v1/machines/{machine_id}/readings`; the service validates the JSON and writes it through the repository; the response includes the recorded reading, UTC receipt time, and explicit data source.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | API status and current integration/storage notices |
| `POST` | `/api/v1/auth/login` | Authenticate and receive a signed bearer token |
| `GET` | `/api/v1/auth/me` | Return the authenticated user's profile |
| `POST` | `/api/v1/users` | Admin-only operator account creation |
| `GET` | `/api/v1/machines` | List registered machines |
| `POST` | `/api/v1/machines` | Register a machine |
| `GET` | `/api/v1/machines/{machine_id}` | Retrieve a machine |
| `POST` | `/api/v1/machines/{machine_id}/readings` | Validate and record a sensor reading |
| `GET` | `/api/v1/machines/{machine_id}/readings?limit=100` | Retrieve recent readings; limit 1–500 |

Machine creation body:

```json
{
  "machine_id": "M001",
  "name": "Press 1"
}
```

Sensor-reading body:

```json
{
  "type": "L",
  "air_temperature_k": 300.0,
  "process_temperature_k": 310.0,
  "rotational_speed_rpm": 1500,
  "torque_nm": 40.0,
  "tool_wear_min": 100,
  "data_source": "simulated"
}
```

`data_source` is required and must be `simulated` or `sensor`. Sensor measurements must be finite JSON numbers; extra fields are rejected. The accepted product type values are `L`, `M`, and `H`, matching the inspected dataset. Measurements are not range-clamped, so later anomaly detection can inspect out-of-distribution readings.

Errors use a consistent JSON shape:

```json
{
  "error": {
    "code": "invalid_sensor_value",
    "message": "torque_nm must be finite."
  }
}
```

## Windows PowerShell setup and run

Run these commands from the project root:

```powershell
python -m pip install -r backend/requirements.txt
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
```

In another PowerShell window, check the API, log in, and register a machine:

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/v1/health
$login = Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:5000/api/v1/auth/login `
  -ContentType 'application/json' `
  -Body '{"email":"admin@example.com","password":"replace-with-your-admin-password"}'
$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:5000/api/v1/machines `
  -Headers $headers `
  -ContentType 'application/json' `
  -Body '{"machine_id":"M001","name":"Press 1"}'
```

Run backend tests:

```powershell
python -m unittest discover -s backend/tests -v
```

## Next integration work

Later phases connect validated readings to the existing prediction/anomaly modules and then to the frontend.
