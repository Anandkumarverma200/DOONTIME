# Phase 3: Failure Prediction Model

## Scope and dataset

This phase trains and evaluates a Random Forest classifier using the AI4I 2020 synthetic dataset. The saved model score is **not a guaranteed real-world machine failure probability** and must not be presented as one.

- Source CSV: `dataset/ai4i2020.csv`
- Source rows: 10,000
- Training rows: 8,000
- Held-out test rows: 2,000 (68 failures)
- Target: `Machine failure`
- Model: Random Forest with sigmoid calibration using 5-fold stratified cross-validation on training data
- Class imbalance: `class_weight='balanced_subsample'`
- Random seed: 42
- Decision threshold: 0.50 (fixed before test evaluation)
- scikit-learn version: 1.9.0

The train/test split is stratified and random because the source has no machine identifier or timestamp. This is not a temporal, machine-held-out, or external validation.

## Input handling

The model uses only `Type` and the five numeric sensor/process features. `UDI`, `Product ID`, and `TWF`, `HDF`, `PWF`, `OSF`, and `RNF` are excluded from model inputs. The primary target remains `Machine failure`; its previously observed 27-row disagreement with the mode flags is not repaired or hidden.

One-hot encoding and numeric scaling are fit inside the model pipeline. Calibration folds are created only from the training partition; the held-out test partition is used once for the metrics below.

## Held-out test metrics

| Metric | Value |
| --- | ---: |
| Accuracy | 0.9825 |
| Precision (failure class) | 0.7895 |
| Recall (failure class) | 0.6618 |
| F1 (failure class) | 0.7200 |
| ROC-AUC | 0.9651 |
| Average precision (PR-AUC) | 0.7618 |
| Brier score (lower is better) | 0.0143 |

ROC-AUC and average precision evaluate ranking across score thresholds. Precision, recall, F1, and the confusion matrix use the fixed decision threshold shown above. The Brier score and reliability diagram describe score calibration on this test split; they do not establish calibration on real equipment.

### Confusion matrix

| Actual \ Predicted | Healthy (0) | Failure (1) |
| --- | ---: | ---: |
| Healthy (0) | 1920 | 12 |
| Failure (1) | 23 | 45 |

![Confusion matrix and reliability diagram](../reports/failure_model_performance.png)

## Interpretation and limitations

- A high accuracy can be achieved by favoring the healthy majority, so failure-class recall, precision, F1, and the confusion matrix must be considered together.
- Threshold changes trade precision against recall and must be selected for an explicitly defined operational cost; this evaluation does not tune the threshold on the test set.
- The source is synthetic, row-level process data. It has no real machine identities, time ordering, or external industrial validation.
- Sigmoid calibration is fitted using training-fold predictions and assessed on the held-out synthetic test split. It does not make the score a real-world probability.
- The mode flags disagree with the primary target for 27 source rows; the classifier learns the primary target as provided.

## Artifacts

- Serialized calibrated pipeline: `ml_engine/models/failure_model.joblib`
- Metrics JSON: `reports/failure_model_metrics.json`
- Evaluation figure: `reports/failure_model_performance.png`

## Reproducing the run

From the project root in Windows PowerShell:

```powershell
python -m pip install -r ml_engine/requirements.txt
python -m ml_engine.train_model
python -m unittest discover -s ml_engine/tests -v
```
