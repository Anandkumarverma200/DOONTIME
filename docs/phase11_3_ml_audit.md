# Phase 11.3: Machine Learning Audit and Verification

## Scope and inspected files

Inspected the AI4I source and preprocessing, training, inference, and evaluation code:

- `dataset/ai4i2020.csv`, `dataset/README.md`
- `ml_engine/preprocessing.py`, `ml_engine/train_model.py`, `ml_engine/failure_prediction.py`, `ml_engine/anomaly_detection.py`, `ml_engine/eda.py`
- `ml_engine/models/failure_model.joblib`, `ml_engine/models/anomaly_detector.joblib`
- `ml_engine/tests/test_preprocessing.py`, `ml_engine/tests/test_failure_prediction.py`, `ml_engine/tests/test_anomaly_detection.py`
- `backend/services/ml_service.py`, `backend/services/machine_service.py`, `backend/tests/test_api.py`
- `reports/failure_model_metrics.json`, `reports/anomaly_metrics.json`
- `docs/phase2_eda.md`, `docs/phase3_model_evaluation.md`, `docs/phase4_anomaly_evaluation.md`

Added focused regression coverage in `ml_engine/tests/test_model_audit.py` and `backend/tests/test_ml_service.py`.

## Existing ML architecture

- Failure scoring is a scikit-learn `CalibratedClassifierCV` around a pipeline containing a `ColumnTransformer` and a 300-tree `RandomForestClassifier`. Numeric features are standardized; `Type` is one-hot encoded with unknown categories ignored. The classifier uses `min_samples_leaf=2`, `balanced_subsample` class weighting, and sigmoid calibration.
- Anomaly detection is an independent `StandardScaler` plus 300-tree `IsolationForest` pipeline. It does not consume the failure target or mode labels.
- Both artifacts and inference code use explicit feature schemas and return separate outputs. An anomaly score is not a failure prediction.

## Dataset preprocessing and leakage

The validated AI4I CSV has 10,000 rows and 14 columns. The inspected source has no missing values, duplicate full rows, duplicate `UDI` values, or duplicate `Product ID` values. Numeric measures and labels are numeric; `Product ID` and `Type` are text. The validator converts required numeric columns, rejects missing/non-finite values, rejects empty text, and requires binary target and mode flags. It does not itself reject duplicate records; the source was independently checked and contained none.

`Machine failure` is the primary target. The failure classifier uses only `Type` and the five sensor/process features. `UDI`, `Product ID`, `TWF`, `HDF`, `PWF`, `OSF`, and `RNF` are excluded. The anomaly detector uses only the five numeric sensor/process features. Inference rejects extra fields, and both inference helpers select features in the declared schema order.

The classifier uses a stratified 80/20 random split with seed 42, followed by five-fold stratified calibration within the training portion. Its scaler and encoder are fitted in the model pipeline, not on the held-out test rows. Re-running the split and scoring the loaded artifact reproduced all recorded test metrics. This is reproducible row-level synthetic benchmark evaluation, not temporal or machine-held-out validation.

The source has 27 rows where `Machine failure` differs from whether any mode flag is positive: 9 positive primary targets have no positive mode flag, while 18 rows have `RNF=1` and `Machine failure=0`. No row was altered or discarded. The primary target remains authoritative for this classifier.

## Failure prediction and failure-mode support

The loaded classifier returns the positive-class `predict_proba` score. It is explicitly described as a **sigmoid-calibrated synthetic benchmark estimate**, not a guaranteed real-world failure probability. Display risk thresholds are 0.30, 0.60, and 0.80: scores below 0.30 are `LOW`, below 0.60 are `MEDIUM`, below 0.80 are `HIGH`, and 0.80 or higher are `CRITICAL`. Thresholds must be strictly increasing and within [0, 1]. Sensor fields must be complete, numeric, and finite; target/identifier fields are rejected.

The five mode flags are dataset labels only. No individual TWF, HDF, PWF, OSF, or RNF classifier exists, and the inference path neither predicts these modes nor derives them from the failure score. The API does not claim per-mode prediction.

## Anomaly detection

The saved detector has the expected five numeric features, a fitted `StandardScaler`, 300 Isolation Forest estimators, contamination 0.03, and seed 42. Lower `decision_function` scores indicate more unusual patterns; `predict` marks the anomaly class. The inference code rejects non-finite scores and invalid sensor input.

Severity cutoffs are fitted from the training score distribution at the 0.5th and 2nd percentiles and applied to flagged anomalies. Range flags use fitted 1st–99th percentile bounds for each feature; they are descriptive indicators, not a complete explanation of multivariate detections.

The report's 300/10,000 flagged rows (3%) are in-sample descriptive counts from an unsupervised model with contamination 0.03. There are no ground-truth anomaly labels, so these are not accuracy, precision, recall, or demonstrated detection performance.

## Saved model and backend verification

Both joblib artifacts exist, load successfully, and retain their expected schemas and metadata:

- Failure artifact: 9,094,761 bytes; bundle contains model, feature columns, target column, decision threshold, and score semantics. The target is `Machine failure`, the threshold is 0.5, and the model is a calibrated classifier.
- Anomaly artifact: 4,141,791 bytes; bundle contains model, five feature columns, contamination, random seed, severity cutoffs, range bounds, quantiles, and score semantics.

Valid sample sensor readings produced finite failure and anomaly outputs. The failure score and anomaly score retain distinct semantics. Missing model paths raise `FileNotFoundError`; corrupted artifacts raise a deserialization error. The backend logs inference exceptions and re-raises them rather than returning a success-shaped fallback.

`backend/services/ml_service.py` maps the application names to the model's expected feature names and order. The failure model receives product type and all five sensor readings; the anomaly model receives only the five numeric sensor readings. Neither receives target labels or identifiers. The nested `prediction` and `anomaly` response structures and risk categories match the existing service contract; no API response format was changed.

## Evaluation verification

The loaded failure artifact was scored against a fresh reconstruction of the documented split (stratify, test size 0.2, random state 42), without retraining or writing artifacts. Every reported metric and confusion-matrix cell matched `reports/failure_model_metrics.json`:

| Metric | Recorded and reproduced |
| --- | ---: |
| Accuracy | 0.9825 |
| Precision (failure class) | 0.7894736842 |
| Recall (failure class) | 0.6617647059 |
| F1 (failure class) | 0.7200 |
| ROC-AUC | 0.9651230057 |
| Average precision | 0.7617988626 |
| Brier score | 0.0142796236 |
| Confusion matrix | `[[1920, 12], [23, 45]]` |

These are held-out results on a synthetic, randomly split dataset. They do not establish real-world performance or probability calibration.

## Tests, issues, and fixes

Executed after adding focused regression tests:

- `python -m unittest discover -s ml_engine/tests -v` — **17 tests passed**.
- `python -m unittest discover -s backend/tests -v` — **41 tests passed**.
- `git diff --check` — passed.

The added tests cover successful artifact loading and sample predictions, missing/corrupted artifacts, non-finite estimator scores, backend feature mapping and output shape, and logged/propagated backend inference errors. Existing tests cover preprocessing, leakage exclusion, input validation, risk boundaries, and anomaly classification.

No production-code defect requiring behavioral changes was found. The identified test gaps were addressed with tests only. No existing source, report, model artifact, database, or frontend file was modified; the trained model artifacts were not overwritten or retrained.

## Remaining limitations

- Synthetic benchmark metrics do not guarantee real-world behavior; there is no temporal, machine-held-out, or external validation.
- Failure-mode-specific prediction is not implemented.
- The unsupervised anomaly report has no labeled validation set; its counts are descriptive only.
- Duplicate records are measured in the checked-in dataset but are not rejected by `validate_dataset`.
- Risk thresholds, anomaly severity/range heuristics, and operational actions need domain validation on real machine data before operational use.

**Phase 11.3 status: COMPLETE.**
