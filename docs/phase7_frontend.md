# Phase 7: React Operations Dashboard

## What this phase adds

- A responsive React dashboard with a dark industrial theme and routes for dashboard, machine monitoring, predictions, anomalies, maintenance, and analytics.
- A login screen and authenticated API client that use the Phase 6 Flask authentication endpoints. The access token is kept in `sessionStorage`, not browser local storage.
- Machine registry and detail views backed by the existing machine and sensor-reading APIs. Reading source labels are shown so simulated data is not mistaken for live sensor data.
- Later phases extended these pages with stored model results, automated work orders, analytics, and exports. The current implemented behavior is summarized below.

The dashboard and detail pages display API data. Machine-detail simulation creates labeled readings through the API; it is not live sensor streaming.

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
| Dashboard | Loads aggregate counts from `/api/v1/analytics/summary` and machine names from `/api/v1/machines` independently; previews the latest readings included in the summary response. |
| Machine monitoring | Lists and registers machines from the API. It does not claim live telemetry or a monitoring status that the registry endpoint does not provide. |
| Machine detail | Loads machine metadata and stored readings; supports one-shot and guarded five-second labeled simulation. |
| Failure prediction | Displays stored model outputs and labels scores as benchmark estimates rather than guarantees. |
| Anomaly detection | Displays stored Isolation Forest results and distinguishes anomaly flags from failure probabilities. |
| Maintenance | Lists persisted work orders and updates pending/in-progress lifecycle status. |
| Analytics and reports | Independently loads operational summary and model metrics; supports authenticated maintenance CSV export and browser print-to-PDF. |

Session validation preserves credentials during temporary network or server failures, gates protected content until validation succeeds, and clears credentials on an explicit unauthorized response or manual sign-out.

## Validation

Run these commands from `frontend`:

```powershell
npm run lint
npm run build
node --test tests\api.test.js tests\simulation-scheduler.test.js
```

The dashboard and machine pages use authenticated API data; local end-to-end verification still requires a running Flask service, MySQL, and configured local credentials.
