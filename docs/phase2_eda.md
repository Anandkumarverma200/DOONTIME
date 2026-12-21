# Phase 2: Exploratory Data Analysis

Generated from the inspected source CSV by `python -m ml_engine.eda`.
This is descriptive analysis only; no model has been trained and no synthetic records are included.

## Dataset and data quality

- Rows: **10,000**
- Columns: **14**
- Duplicate full rows: **0**
- Duplicate `UDI` values: **0**
- Duplicate `Product ID` values: **0**

| Column | Missing values |
| --- | --- |
| UDI | 0 |
| Product ID | 0 |
| Type | 0 |
| Air temperature [K] | 0 |
| Process temperature [K] | 0 |
| Rotational speed [rpm] | 0 |
| Torque [Nm] | 0 |
| Tool wear [min] | 0 |
| Machine failure | 0 |
| TWF | 0 |
| HDF | 0 |
| PWF | 0 |
| OSF | 0 |
| RNF | 0 |

No imputation or row removal is applied. Missing values are reported and rejected by the preprocessing validator.

## Numeric feature summary

| Feature | Mean | Std. dev. | Min | Median | Max |
| --- | --- | --- | --- | --- | --- |
| Air temperature [K] | 300.005 | 2.000 | 295.300 | 300.100 | 304.500 |
| Process temperature [K] | 310.006 | 1.484 | 305.700 | 310.100 | 313.800 |
| Rotational speed [rpm] | 1538.776 | 179.284 | 1168.000 | 1503.000 | 2886.000 |
| Torque [Nm] | 39.987 | 9.969 | 3.800 | 40.100 | 76.600 |
| Tool wear [min] | 107.951 | 63.654 | 0.000 | 108.000 | 253.000 |

## Primary target balance

| Machine failure | Rows | Share |
| --- | --- | --- |
| 0 | 9661 | 96.61% |
| 1 | 339 | 3.39% |

The positive class is rare. Accuracy by itself is not a suitable model-selection measure; later evaluation should emphasize failure recall and precision, F1, a confusion matrix, and appropriate ranking/calibration metrics.

## Failure rate by product type

| Type | Rows | Failures | Failure rate |
| --- | --- | --- | --- |
| H | 1003 | 21 | 2.094% |
| L | 6000 | 235 | 3.917% |
| M | 2997 | 83 | 2.769% |

These are descriptive rates for this synthetic dataset, not real-machine risk estimates.

## Failure-mode flag audit

| Flag | Positive rows |
| --- | --- |
| TWF | 46 |
| HDF | 115 |
| PWF | 95 |
| OSF | 98 |
| RNF | 19 |

- Rows where `Machine failure` disagrees with whether any mode flag is positive: **27**.
- `Machine failure = 1` with no positive mode flag: **9**.
- `RNF = 1` while `Machine failure = 0`: **18**.
- Mode flags are not mutually exclusive. Keep them out of model inputs and do not replace the primary target with their logical OR.

## Sensor relationships

The strongest absolute pairwise Pearson correlation among the five measured features is between `Air temperature [K]` and `Process temperature [K]` (**r = 0.876**). Correlation is descriptive and does not establish cause.

## Charts

![Machine failure target distribution](../reports/eda/target_distribution.png)

![Sensor and process feature distributions](../reports/eda/sensor_distributions.png)

![Sensor-feature correlation](../reports/eda/sensor_correlation.png)

![Failure rate by product type](../reports/eda/failure_rate_by_type.png)

![Failure-mode flag counts](../reports/eda/failure_mode_counts.png)

## Preprocessing decisions

- Use `Machine failure` as the primary binary target.
- Select only `Type` and the five measured sensor/process features as model inputs.
- Exclude `UDI`, `Product ID`, and all five failure-mode flags to avoid identifier and target leakage.
- One-hot encode `Type` and scale numeric columns through a scikit-learn transformer fitted only inside a later training pipeline.
- Do not impute or drop rows silently. The current source has no missing values; any future data-quality issue should be surfaced explicitly.
- This dataset has no machine IDs or timestamps. Do not treat `UDI` as time or claim that this evaluation is a live/temporal forecast.

## Reproducing this report

Run these commands from the project root in Windows PowerShell:

```powershell
python -m pip install -r ml_engine/requirements.txt
python -m ml_engine.eda
python -m unittest discover -s ml_engine/tests -v
```
