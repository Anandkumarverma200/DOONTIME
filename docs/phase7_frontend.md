# Phase 7: React Operations Dashboard

## What this phase adds

- A responsive React dashboard with a dark industrial theme and routes for dashboard, machine monitoring, predictions, anomalies, maintenance, and analytics.
- A login screen and authenticated API client that use the Phase 6 Flask authentication endpoints. The access token is kept in `sessionStorage`, not browser local storage.
- Machine registry and detail views backed by the existing machine and sensor-reading APIs. Reading source labels are shown so simulated data is not mistaken for live sensor data.
- Clear "Not integrated" states for predictions, anomaly results, work orders, and analytics. Those API workflows are not implemented yet, so the UI does not display fabricated results.

The dashboard currently displays data returned by the API; it does not generate or stream sensor readings. Real-time simulation and model/API integration belong to Phase 8.

## Technology roles

- **React** builds the page and reusable interface components.
- **React Router** maps URLs to dashboard pages.
- **Tailwind CSS** is configured for utility styling; the current dashboard's detailed component styling is in `src/App.css`.
- **Chart.js** with `react-chartjs-2` renders the stored temperature history.
- **Framer Motion** provides restrained route transitions.
- **Vite** runs the development server and creates the production frontend bundle.

The browser calls the Flask REST API through `src/services/api.js`. In development, Vite forwards `/api` requests to `http://127.0.0.1:5000`; set `DOONTIME_API_TARGET` in the frontend process environment to use a different backend host. The optional `VITE_API_BASE_URL` setting changes the API base URL (default `/api/v1`).

## Run locally (Windows PowerShell)

Use one PowerShell window for the backend and another for the frontend.

1. Complete the MySQL schema, secret, and admin setup in the [Phase 6 guide](phase6_mysql_auth.md).
2. In the backend window, from the project root, activate the Python environment/configuration described in Phase 6 and start Flask:

   ```powershell
   python -m flask --app backend.app run --host 127.0.0.1 --port 5000
   ```

3. In the frontend window, install packages and start Vite:

   ```powershell
   Set-Location .\frontend
   npm install
   npm run dev
   ```

4. Open the local URL printed by Vite (normally `http://localhost:5173`) and sign in with an operator account created through the Phase 6 admin flow.

If the backend or database is unavailable, the UI reports that connection state and does not substitute sample records. For local front-end development without a configured backend, login and API-backed pages will therefore remain unavailable.

## Available and not-yet-integrated pages

| Page | Current behavior |
| --- | --- |
| Dashboard | Summarizes registered machines and available recorded readings; indicates when future AI or maintenance data is not connected. |
| Machine monitoring | Lists machines from the API and supports registering a machine. |
| Machine detail | Shows the latest stored sensor values, source label, temperature chart, and available reading history. |
| Failure prediction | Explains that model predictions are not yet exposed by the Flask API. |
| Anomaly detection | Explains that anomaly results are not yet exposed by the Flask API. |
| Maintenance | Explains that work-order management is not yet exposed by the Flask API. |
| Analytics and reports | Explains that analytics and report export are not yet integrated. |

## Validation

Run these commands from `frontend`:

```powershell
npm run lint
npm run build
```

The pages were smoke-checked in a browser with API fixtures to verify the dashboard, machine list/detail, temperature readings, and unavailable-feature messaging. Fixture values were test-only and are not application data. The backend still requires local MySQL credentials and a configured signing secret before real login and data flows can be verified end to end.
