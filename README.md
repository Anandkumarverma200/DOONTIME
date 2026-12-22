# DO0NTIME

DO0NTIME is an AI-assisted predictive-maintenance demonstration using the AI4I 2020 public dataset. It contains:

- Leakage-conscious preprocessing and held-out Random Forest evaluation
- Isolation Forest anomaly detection
- Flask REST APIs with MySQL persistence and bearer authentication
- A responsive React/Vite operations dashboard
- Labeled sensor simulation
- Automatic threshold-based maintenance work orders
- Analytics and maintenance report export

## Windows quick start

Start from the project root.

1. Prepare MySQL and Flask using [docs/phase6_mysql_auth.md](docs/phase6_mysql_auth.md).
2. Install dependencies:

   ```powershell
   python -m pip install -r backend\requirements.txt
   python -m pip install -r ml_engine\requirements.txt
   Set-Location .\frontend
   npm ci
   Set-Location ..
   ```

3. Start Flask in the backend environment configured with MySQL credentials:

   ```powershell
   python -m flask --app backend.app run --host 127.0.0.1 --port 5000
   ```

4. Start Vite in another PowerShell window:

   ```powershell
   Set-Location .\frontend
   npm run dev
   ```

## Verification

```powershell
python -m unittest discover -s backend/tests -v
python -m unittest discover -s ml_engine/tests -v
Set-Location .\frontend
npm run lint
npm run build
```

## Documentation

- [Phase 1–6 project findings and setup](docs/dataset_analysis.md)
- [Phase 6 MySQL final verification](docs/phase6_final_verification.md)
- [Phase 7 frontend](docs/phase7_frontend.md)
- [Phase 8 ML integration](docs/phase8_integration.md)
- [Phase 9 maintenance](docs/phase9_maintenance.md)
- [Phase 10 analytics and deployment](docs/phase10_testing_deployment.md)
- [Phase 11 final audit](docs/phase11_final_audit.md)
- [Phase 11.2 frontend audit](docs/phase11_2_frontend_audit.md)

Model scores are benchmark estimates and simulated readings are not live IoT measurements.
