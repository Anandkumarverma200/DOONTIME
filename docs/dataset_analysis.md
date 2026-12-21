# Phase 1: Dataset Collection and Analysis

## Source and collection

- **Dataset:** Predictive Maintenance Dataset (AI4I 2020)
- **Author:** Stephan Matzka
- **Current Kaggle listing:** [stephanmatzka/predictive-maintenance-dataset-ai4i-2020](https://www.kaggle.com/datasets/stephanmatzka/predictive-maintenance-dataset-ai4i-2020)
- **Requested listing:** `stephanmatzka/predictive-maintenance-dataset` no longer resolves. Kaggle's public dataset search identifies the current `...-ai4i-2020` listing by the same author.
- **Version inspected:** 2
- **Downloaded file:** [`dataset/ai4i2020.csv`](../dataset/ai4i2020.csv)
- **License:** CC BY-NC-SA 4.0. See [`dataset/README.md`](../dataset/README.md) for attribution and citation.

The archive was downloaded from the current Kaggle listing and its CSV was inspected directly. The observations below describe that file, not just the Kaggle listing description.

## Observed structure

The file contains **10,000 rows and 14 columns**. There are no empty fields, no duplicate full rows, and both `UDI` and `Product ID` are unique across all rows.

| Column | Observed values / type | Initial interpretation |
| --- | --- | --- |
| `UDI` | Integer-like, 1–10,000 | Unique row identifier; not a timestamp or sensor measurement |
| `Product ID` | Text, 10,000 distinct values | Unique product identifier; not a machine identifier |
| `Type` | `L`, `M`, `H` | Categorical product variant; counts are L: 6,000, M: 2,997, H: 1,003 |
| `Air temperature [K]` | Numeric, 295.3–304.5 | Sensor feature in kelvin |
| `Process temperature [K]` | Numeric, 305.7–313.8 | Sensor feature in kelvin |
| `Rotational speed [rpm]` | Integer-like, 1,168–2,886 | Sensor feature in revolutions per minute |
| `Torque [Nm]` | Numeric, 3.8–76.6 | Sensor feature in newton-metres |
| `Tool wear [min]` | Integer-like, 0–253 | Sensor/process feature in minutes |
| `Machine failure` | Integer label, 0 or 1 | Main binary failure target |
| `TWF` | Integer label, 0 or 1 | Tool wear failure flag |
| `HDF` | Integer label, 0 or 1 | Heat dissipation failure flag |
| `PWF` | Integer label, 0 or 1 | Power failure flag |
| `OSF` | Integer label, 0 or 1 | Overstrain failure flag |
| `RNF` | Integer label, 0 or 1 | Random failure flag |

The CSV uses headers with units in brackets. It has no `Failure Type` column; the five separate mode flags above are present instead.

## Target balance and label check

`Machine failure` is 1 for **339 rows (3.39%)** and 0 for **9,661 rows (96.61%)**. This is a strongly imbalanced classification target; accuracy alone would be misleading.

Observed positive counts for the mode flags are:

| Flag | Positive rows |
| --- | ---: |
| `TWF` | 46 |
| `HDF` | 115 |
| `PWF` | 95 |
| `OSF` | 98 |
| `RNF` | 19 |

The mode flags can overlap, and, importantly, they do **not** exactly agree with the main target in this downloaded file: **9 rows** have `Machine failure = 1` with all five mode flags 0, while **18 rows** have `RNF = 1` with `Machine failure = 0`. Therefore, do not reconstruct the primary target as the OR of the mode flags or silently treat the mode flags as mutually exclusive ground truth. If mode-specific modeling or analysis is needed, investigate and report this discrepancy explicitly.

## Modeling and product implications

- Treat each row as a synthetic operating observation, not as a distinct machine or a timestamped history. The data has no machine identifier, timestamps, or live sensor stream.
- `UDI` and `Product ID` are identifiers, not predictive sensor inputs. Exclude them from model features to avoid learning row or product identity.
- `Type` is categorical and needs an explicit encoding if used. The five measured columns are the available sensor/process features.
- Use `Machine failure` as the primary target unless a later, documented investigation justifies another target. Keep failure-mode labels out of the input features to avoid target leakage.
- Preserve the failure/healthy class imbalance in evaluation. Prioritize failure-class recall and precision, F1, a confusion matrix, and ROC-AUC where appropriate; assess probability calibration before describing scores as probabilities.
- Any simulated machine identities, timestamps, and streaming readings added later must be clearly marked as simulation data and kept distinct from the original observations.

## Scope status

Phase 1 is complete: the current Kaggle source was identified, its CSV was collected, and its actual structure and target labels were inspected. Phase 2 preprocessing and exploratory analysis are documented in the [Phase 2 EDA report](phase2_eda.md) and implemented in the [preprocessing module](../ml_engine/preprocessing.py). Phase 3 model development and held-out evaluation are documented in the [Phase 3 model report](phase3_model_evaluation.md). Phase 4's unsupervised anomaly detector is implemented in [anomaly_detection.py](../ml_engine/anomaly_detection.py), with findings in the [Phase 4 report](phase4_anomaly_evaluation.md). Phase 5's API contract is documented in the [Phase 5 API report](phase5_api.md). Phase 6 adds MySQL persistence and authentication; setup and limitations are documented in the [Phase 6 guide](phase6_mysql_auth.md). Phase 7 adds the React operations dashboard; setup is documented in the [Phase 7 guide](phase7_frontend.md). Phase 8 connects model inference, stored predictions/anomalies, and labeled simulation to Flask and React; behavior is documented in the [Phase 8 guide](phase8_integration.md). Phase 9 adds configurable automatic work-order creation, duplicate prevention, lifecycle updates, and maintenance history UI; implementation is documented in the [Phase 9 guide](phase9_maintenance.md). Phase 10 adds real analytics, model-report summaries, CSV export, browser print-to-PDF, testing/deployment guidance, and a project README; implementation is documented in the [Phase 10 guide](phase10_testing_deployment.md).
