# Phase 9: Automated Maintenance Work Orders

## Workflow

After a sensor reading is analyzed:

1. The failure prediction returns a benchmark risk score and category.
2. The score is compared with `DOONTIME_WORK_ORDER_THRESHOLD`, which defaults to `0.80`.
3. If the score meets the threshold, the API creates a pending work order.
4. An unresolved work order prevents another work order for the same machine.
5. Operators can move the work order to `in_progress` or `completed`.
6. Completed work orders allow future unresolved alerts to create a new work order.

The configured threshold is an application rule, not a calibrated real-world probability guarantee.

## Configuration

Set an override in the PowerShell backend environment:

```powershell
$env:DOONTIME_WORK_ORDER_THRESHOLD = '0.60'
```

Valid values are between `0` and `1`. Restart Flask after changing the environment variable.

## REST endpoints

```text
GET   /api/v1/work-orders
GET   /api/v1/machines/<machine_id>/work-orders
PATCH /api/v1/work-orders/<work_order_id>
```

Status updates accept:

```json
{"status":"pending"}
{"status":"in_progress"}
{"status":"completed"}
```

All work-order endpoints require authentication.

## Duplicate prevention

Both repositories reject:

- A second unresolved work order for the same machine.
- A work order linked to the same prediction ID.

The MySQL schema also contains a unique `prediction_id` constraint for persisted duplicate prevention. A completed work order remains in maintenance history.

## Work-order fields

Each work order includes:

- Work-order ID
- Machine ID
- Prediction ID
- Failure probability
- Risk level
- Problem description
- Recommended action
- Status
- Creation and update timestamps

## UI behavior

The Maintenance page lists persisted work orders and allows pending orders to start and in-progress orders to complete. The dashboard displays the count of pending and in-progress work orders.

## Validation

Run backend tests and frontend checks:

```powershell
python -m unittest discover -s backend/tests -v
Set-Location .\frontend
npm run lint
npm run build
```
