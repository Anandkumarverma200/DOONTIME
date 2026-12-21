# Phase 8: ML and Frontend Integration

## What this phase adds

- Failure-risk and anomaly inference runs automatically after an authenticated sensor-reading request.
- Predictions and anomaly results are persisted with their source `reading_id`.
- Prediction and anomaly history is available through authenticated Flask REST endpoints.
- The React prediction and anomaly pages show real stored model outputs.
- The machine detail page can generate one labeled simulated reading or run a five-second simulation.

This phase connects the existing ML artifacts to the existing Flask and React layers. It does not add maintenance work orders or real IoT hardware.

## Model semantics

The Random Forest bundle is loaded once and receives:

- `Type`
- Air temperature
- Process temperature
- Rotational speed
- Torque
- Tool wear

The returned score is a sigmoid-calibrated AI4I benchmark estimate. It is not a guaranteed real-world failure probability.

The Isolation Forest receives only the five numeric sensor/process features. Its lower decision score indicates a more unusual pattern. It is separate from failure risk and has no ground-truth anomaly labels from the source dataset.

## API endpoints

Creating a reading now returns the stored reading plus prediction and anomaly objects:

```text
POST /api/v1/machines/<machine_id>/readings
POST /api/v1/machines/<machine_id>/simulate
GET  /api/v1/machines/<machine_id>/predictions?limit=100
GET  /api/v1/machines/<machine_id>/anomalies?limit=100
GET  /api/v1/predictions?limit=100
GET  /api/v1/anomalies?limit=100
```

All routes require the signed bearer token returned by login. The simulation endpoint randomly selects an AI4I source observation, sends it through normal validation and model inference, and labels it `simulated`.

Example sensor reading:

```powershell
$login = Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:5000/api/v1/auth/login `
  -ContentType 'application/json' `
  -Body '{"email":"operator@example.com","password":"replace-in-local-shell"}'
$headers = @{ Authorization = "Bearer $($login.access_token)" }
$body = @{
  type = "L"
  air_temperature_k = 300.1
  process_temperature_k = 310.5
  rotational_speed_rpm = 1500
  torque_nm = 40.2
  tool_wear_min = 100
  data_source = "simulated"
} | ConvertTo-Json
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:5000/api/v1/machines/M001/readings `
  -Headers $headers `
  -ContentType 'application/json' `
  -Body $body
```

## Run and verify

Start MySQL and Flask using the Phase 6 credentials, then start Vite:

```powershell
python -m flask --app backend.app run --host 127.0.0.1 --port 5000
Set-Location .\frontend
npm run dev
```

On a machine detail page, use **Generate simulated reading** once or **Start 5-second simulation**. Then open Failure prediction or Anomaly detection to inspect persisted results.

Run verification from the project root and frontend:

```powershell
python -m unittest discover -s backend/tests -v
Set-Location .\frontend
npm run lint
npm run build
```
