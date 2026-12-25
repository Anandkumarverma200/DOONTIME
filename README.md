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
- [Phase 11.6 live environment verification](docs/phase11_6_live_environment_verification.md)
- [Phase 11.7 final closure report](docs/phase11_7_final_closure_report.md)
- [Phase 11.8 controlled Windows live verification](docs/phase11_8_controlled_windows_live_verification.md)
- [Consolidated Phase 11 completion report](docs/phase11_completion_report.md)
- [Phase 11 server-side token revocation remediation](docs/phase11_server_side_token_revocation_remediation.md)
- [Phase 11 logout failure handling remediation](docs/phase11_logout_failure_handling_remediation.md)
- [Phase 11 MySQL and concurrency verification](docs/phase11_mysql_concurrency_verification.md)
- [Phase 11 SQL final closure report](docs/phase11_sql_final_closure_report.md)

## Master roadmap status

- Phases 1–10: Implemented.
- Phase 11.1: Implementation and isolated verification complete; live concurrency remains separate.
- Phase 11.2: Partially complete; live frontend evidence is consolidated in Phase 11.8.
- Phase 11.3: Complete.
- Phase 11.4: Partially complete; live database integrity evidence is consolidated in Phase 11.8.
- Phase 11.5: Partially complete; controlled live browser/API evidence is consolidated in Phase 11.8.
- Phase 11.6: Partially complete; environment limitations are preserved.
- Phase 11.7: Partial/remediation required; evidence consolidated.
- Phase 11.8: **Complete with documented limitations**.
- Server-side token revocation remediation: **Implementation complete and isolated tests pass**; manual MySQL migration and live MySQL restart/multi-worker verification remain.
- Logout failure handling: **High-severity finding resolved**; failed or unavailable logout requests preserve credentials and display an unconfirmed-revocation warning.
- Isolated MySQL/transaction concurrency verification: **Blocked**; credentials or an approved isolated test account are required. No existing database was touched.
- Entire Phase 11: **Partially complete – live verification and production-control decisions remain**.
- Phase 12: Not started.

Model scores are benchmark estimates and simulated readings are not live IoT measurements.
