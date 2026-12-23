# Phase 11.5: End-to-End Integration Testing

## Startup and environment

The frontend was built and started locally with Vite. The login page loaded at `http://127.0.0.1:5173/login`. Its health request was proxied to `127.0.0.1:5000` and failed with `ECONNREFUSED`/HTTP 502 because no backend server could start without the required MySQL user/password environment variables. The application factory reported only the missing variable names; no secret values were displayed. The MySQL 8.0 service is present/running, but no DB credentials or auth secret are configured in the process.

The browser snapshot showed the sign-in page and its API-unavailable state. No browser JavaScript page errors were observed; the health API requests failed as expected. At viewport widths 390, 768, and 1440 px, the login page had no horizontal overflow. Authenticated browser routes, backend communication, and live database persistence could not be exercised. The temporary Vite process was stopped after the smoke test.

## Isolated end-to-end API workflow

To cover the application despite the unavailable database, an isolated Flask test client used `InMemoryRepository`, ephemeral test-only authentication credentials, and the existing saved ML models. No MySQL was used, no persistent machine or user was created, and generated credentials/tokens were not printed.

Verified in this isolated run:

- Admin login, authenticated current-user lookup, protected-route rejection without a token, operator creation, operator machine access, and operator denial for user creation.
- Machine registration, list/detail lookup, duplicate conflict, and invalid-ID rejection. Machine update is not implemented; the corresponding `PUT` returned 405.
- A low-risk reading returned `LOW` and no work order. A high-scoring reading crossed the configured 0.80 threshold and generated an order.
- A second high-risk reading did not create another unresolved order. The existing order transitioned pending → in-progress → completed, after which a new high-risk reading created a new order.
- Normal and unusual readings produced distinct anomaly classifications; the unusual sample was flagged with a negative Isolation Forest decision score.
- Readings, predictions, anomalies, and work orders were persisted in the in-memory repository and returned through their API routes.
- Analytics summary counts matched the in-memory repository’s aggregate counts; model metrics and CSV endpoints returned success.

This is a real API/model integration check over temporary in-memory storage, not a MySQL persistence test or real-world risk validation. The displayed failure score is a synthetic benchmark estimate, not a guaranteed probability of real equipment failure.

## Database and integrity verification

No live SQL query was run: required MySQL environment variables were absent. Therefore, no claims are made about actual table contents, duplicate machine IDs, orphan references, invalid persisted statuses/categories, timestamps, or SQL aggregate counts. The expected table definitions and relationships are documented in the Phase 11.4 report; they were not compared against a live server. All test records in the end-to-end run existed only in memory and required no cleanup.

The in-memory/API tests cover automatic prediction/anomaly generation, one unresolved work order per machine, status transitions, and generating a later work order after completion. MySQL-specific row locking and rollback are covered by fake-connection unit tests only. A live concurrent MySQL test remains outstanding.

## Browser and frontend

Frontend browser verification was limited to the login page because the API was unavailable. Authenticated dashboard, machines/detail, predictions, anomalies, maintenance, analytics, navigation, and logout could not be exercised in the browser. Existing Node tests cover token attachment, invalid/expired-token clearing, transient errors, manual logout storage cleanup, and simulation scheduling.

No machine-edit UI or API exists today. This workflow was identified as unsupported and was not added as part of this audit.

## Commands and results

| Command | Result |
| --- | --- |
| `python -m unittest discover -s ml_engine/tests -v` | **17 passed** |
| `python -m unittest discover -s backend/tests -v` | **45 passed** |
| `node --test tests\\api.test.js tests\\simulation-scheduler.test.js` (from `frontend`) | **16 passed** |
| `npm run lint` (from `frontend`) | Passed |
| `npm run build` (from `frontend`) | Passed |
| `git diff --check` | Passed |
| Local browser visit to `/login` | Page loaded; backend health proxy returned 502; no horizontal overflow at 390/768/1440 px |
| Isolated in-memory API/ML workflow | Passed; no live MySQL |

## Remaining limitations and status

- No live MySQL connectivity, schema inspection, data integrity queries, SQL aggregate comparison, or actual database persistence was possible.
- Backend startup and authenticated frontend browser tests need valid, privately configured DB credentials and auth secret; no values were requested or changed.
- Live pool exhaustion, server timeout, constraint violations, and transaction rollback remain unverified against MySQL.
- Machine update functionality is absent and returned 405; it was not introduced.

**Phase 11.5 status: PARTIAL** — Regression suites, production frontend build/lint, login-page browser smoke check, and isolated API/ML/work-order workflows passed. Live database-backed end-to-end and authenticated browser verification remain outstanding.
