# Phase 4: Anomaly Detection

## Method and scope

An Isolation Forest is fit without using `Machine failure` or any failure-mode labels. It identifies unusual multivariate sensor patterns; it does not predict equipment failure, and an anomaly does not imply imminent failure.

- Dataset: AI4I 2020 synthetic process observations
- Rows used to fit and summarize this detector: 10,000
- Features: five numeric sensor/process measurements only
- Preprocessing: `StandardScaler` fitted on these observations inside a pipeline
- Isolation Forest: 300 trees, random seed 42
- Contamination setting: 0.030
- Score: `decision_function`; lower values are more unusual, and values below zero are flagged

The contamination setting controls the estimator's training-score cutoff; it is not a measured real-world anomaly rate, failure rate, or calibrated probability. Counts below describe the same observations used to fit the unsupervised model, so they are descriptive and not validation metrics.

## In-sample detection summary

- Flagged rows: **300 / 10,000 (3.00%)**

| Relative severity | Rows |
| --- | ---: |
| CRITICAL | 50 |
| HIGH | 150 |
| MEDIUM | 100 |
| Not flagged | 9700 |

Severity is a relative display heuristic based on the training decision-score distribution: CRITICAL is at or below its 0.5th percentile, HIGH is at or below its 2nd percentile, and other flagged observations are MEDIUM. It is not a maintenance urgency guarantee.

![Training decision score distribution](../reports/anomaly_score_distribution.png)

## Reading-level output

The inference helper returns the anomaly flag, decision score, relative severity, all five sensor readings, univariate range flags, and a cautious recommended action. Range flags indicate values outside the fitted 1st–99th percentile bounds; they are descriptive only and do not explain all multivariate Isolation Forest decisions. Machine IDs and timestamps must be supplied by a future live-data integration because the source dataset contains neither.

## Limitations

- The source contains no ground-truth anomaly labels. Precision, recall, and anomaly-detection accuracy cannot be calculated from this dataset.
- The model is fit on synthetic, row-level historical observations, not live machinery; score distributions may change on real machines or different operating regimes.
- Isolation Forest anomaly flags and Random Forest failure estimates are separate outputs. Do not equate unusual behavior with a predicted failure.
- Validate thresholds, alerts, and severity with domain experts and real operational data before using them for maintenance decisions.

## Artifacts

- Serialized detector: `ml_engine/models/anomaly_detector.joblib`
- Summary JSON: `reports/anomaly_metrics.json`
- Score distribution: `reports/anomaly_score_distribution.png`

## Reproducing the run

From the project root in Windows PowerShell:

```powershell
python -m pip install -r ml_engine/requirements.txt
python -m ml_engine.anomaly_detection
python -m unittest discover -s ml_engine/tests -v
```
