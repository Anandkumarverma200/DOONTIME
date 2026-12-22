# Phase 10: Analytics, Testing, and Deployment

## Analytics

The Analytics page uses application API data:

- Registered machines
- Stored readings
- Stored failure predictions
- Stored anomaly flags
- Active/completed work orders

The dashboard reuses the authenticated `/api/v1/analytics/summary` endpoint for
these aggregate counts and loads the machine registry separately for names and
detail links. Counts are computed from the full repository data, not from the
limited recent-record lists. The `latest_readings` field contains the latest
stored reading for each registered machine and is used for charts and previews.

The held-out Random Forest metrics and in-sample Isolation Forest summary are loaded from the existing report JSON artifacts. They are clearly labeled as benchmark or descriptive outputs.

The maintenance report can be downloaded as CSV. The PDF view button invokes the browser print dialog, where the user can select **Save as PDF**.

## API endpoints

```text
GET /api/v1/analytics/summary
GET /api/v1/analytics/model-metrics
GET /api/v1/reports/maintenance.csv
```

All three endpoints require authentication.

## Install and test on Windows

From the project root:

```powershell
python -m pip install -r backend\requirements.txt
python -m pip install -r ml_engine\requirements.txt
python -m unittest discover -s backend/tests -v
python -m unittest discover -s ml_engine/tests -v
```

Frontend:

```powershell
Set-Location .\frontend
npm install
npm run lint
npm run build
npm run preview
```

`npm run preview` serves the built frontend for local verification. Configure and start the Flask API separately.

## Local production-style backend

The backend requirements now include Waitress for a Windows-compatible WSGI server. Configure MySQL and secrets using the Phase 6 guide, then run:

```powershell
python -m waitress --listen=127.0.0.1:5000 backend.app:create_app
```

This is suitable for a local demonstration or a local network deployment. Before public deployment, add TLS, a reverse proxy, firewall rules, managed secrets, request throttling, centralized logging, backups, and a production database account.

## Deployment checklist

- Apply `backend/database/schema.sql` to MySQL.
- Create the restricted `doontime_app` account.
- Set database environment variables and a stable 32-byte-or-longer auth secret.
- Set `DOONTIME_WORK_ORDER_THRESHOLD` explicitly if the default `0.80` is not required.
- Start Flask/Waitress and verify `/api/v1/health`.
- Start the frontend and set `VITE_API_BASE_URL` or configure the reverse proxy for `/api/v1`.
- Confirm login, machine registration, reading submission, prediction, anomaly, work-order, and CSV flows.
- Keep all source data, model files, reports, and credentials outside public frontend files.
- Remove test accounts and replace test passwords before real deployment.

## Final limitations

- MySQL credentials and a live server are not included in source control.
- Sensor readings are simulated or explicitly submitted; no physical IoT ingestion is active.
- The Random Forest result is a benchmark score, not a guaranteed real-world probability.
- The Isolation Forest summary is in-sample and has no ground-truth anomaly labels.
- No PDF report server is used; browser print-to-PDF is an operator export flow.
