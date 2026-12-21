"""Train, calibrate, and evaluate the AI4I failure classifier."""

import argparse
import json
import os
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from joblib import dump
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline

from ml_engine.preprocessing import (
    DEFAULT_DATASET_PATH,
    MODEL_FEATURES,
    TARGET_COLUMN,
    load_dataset,
    make_preprocessor,
    prepare_features_and_target,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml_engine" / "models" / "failure_model.joblib"
DEFAULT_METRICS_PATH = PROJECT_ROOT / "reports" / "failure_model_metrics.json"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "docs" / "phase3_model_evaluation.md"
DEFAULT_FIGURE_PATH = PROJECT_ROOT / "reports" / "failure_model_performance.png"

MODEL_RANDOM_STATE = 42
TEST_SIZE = 0.2
CALIBRATION_FOLDS = 5
DECISION_THRESHOLD = 0.5


def _validate_settings(test_size: float, threshold: float) -> None:
    if not 0 < test_size < 1:
        raise ValueError("test_size must be greater than 0 and less than 1.")
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be between 0 and 1.")


def _make_model(random_state: int) -> CalibratedClassifierCV:
    base_pipeline = Pipeline(
        steps=[
            ("preprocessing", make_preprocessor()),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=300,
                    min_samples_leaf=2,
                    class_weight="balanced_subsample",
                    random_state=random_state,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    calibration_cv = StratifiedKFold(
        n_splits=CALIBRATION_FOLDS,
        shuffle=True,
        random_state=random_state,
    )
    return CalibratedClassifierCV(
        estimator=base_pipeline,
        method="sigmoid",
        cv=calibration_cv,
        ensemble=False,
    )


def _calculate_metrics(
    target: pd.Series,
    scores: np.ndarray,
    threshold: float,
) -> dict[str, Any]:
    predictions = (scores >= threshold).astype("int8")
    matrix = confusion_matrix(target, predictions, labels=[0, 1])
    return {
        "decision_threshold": threshold,
        "accuracy": float(accuracy_score(target, predictions)),
        "precision": float(precision_score(target, predictions, zero_division=0)),
        "recall": float(recall_score(target, predictions, zero_division=0)),
        "f1": float(f1_score(target, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(target, scores)),
        "average_precision": float(average_precision_score(target, scores)),
        "brier_score": float(brier_score_loss(target, scores)),
        "confusion_matrix": matrix.tolist(),
        "confusion_matrix_labels": ["healthy (0)", "failure (1)"],
        "test_rows": int(len(target)),
        "test_failure_rows": int(target.sum()),
    }


def _save_performance_figure(
    target: pd.Series,
    scores: np.ndarray,
    metrics: dict[str, Any],
    path: Path,
) -> None:
    matrix = np.asarray(metrics["confusion_matrix"])
    figure, axes = plt.subplots(1, 2, figsize=(11, 4.5))

    image = axes[0].imshow(matrix, cmap="Blues")
    axes[0].set_xticks([0, 1], ["Healthy (0)", "Failure (1)"])
    axes[0].set_yticks([0, 1], ["Healthy (0)", "Failure (1)"])
    axes[0].set_xlabel("Predicted")
    axes[0].set_ylabel("Actual")
    axes[0].set_title(f"Confusion matrix (threshold {metrics['decision_threshold']:.2f})")
    for row in range(2):
        for column in range(2):
            axes[0].text(
                column,
                row,
                str(matrix[row, column]),
                ha="center",
                va="center",
                color="black",
            )
    figure.colorbar(image, ax=axes[0], fraction=0.046, pad=0.04)

    observed_rate, mean_score = calibration_curve(
        target,
        scores,
        n_bins=8,
        strategy="quantile",
    )
    axes[1].plot([0, 1], [0, 1], linestyle="--", color="grey", label="Ideal reference")
    axes[1].plot(mean_score, observed_rate, marker="o", color="#378add", label="Test data")
    axes[1].set_xlim(0, 1)
    axes[1].set_ylim(0, 1)
    axes[1].set_xlabel("Mean calibrated model score")
    axes[1].set_ylabel("Observed failure fraction")
    axes[1].set_title("Reliability diagram")
    axes[1].legend()

    figure.suptitle("AI4I synthetic benchmark: failure model evaluation")
    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)


def _write_report(
    metrics: dict[str, Any],
    source_path: Path,
    model_path: Path,
    figure_path: Path,
    random_state: int,
    report_path: Path,
) -> None:
    matrix = metrics["confusion_matrix"]
    relative_figure = Path(
        os.path.relpath(figure_path.resolve(), report_path.parent.resolve())
    ).as_posix()
    source_display = Path(os.path.relpath(source_path.resolve(), PROJECT_ROOT)).as_posix()
    model_display = Path(os.path.relpath(model_path.resolve(), PROJECT_ROOT)).as_posix()
    figure_display = Path(os.path.relpath(figure_path.resolve(), PROJECT_ROOT)).as_posix()
    rows = [
        ("Accuracy", metrics["accuracy"]),
        ("Precision (failure class)", metrics["precision"]),
        ("Recall (failure class)", metrics["recall"]),
        ("F1 (failure class)", metrics["f1"]),
        ("ROC-AUC", metrics["roc_auc"]),
        ("Average precision (PR-AUC)", metrics["average_precision"]),
        ("Brier score (lower is better)", metrics["brier_score"]),
    ]
    lines = [
        "# Phase 3: Failure Prediction Model",
        "",
        "## Scope and dataset",
        "",
        "This phase trains and evaluates a Random Forest classifier using the AI4I 2020 synthetic dataset. The saved model score is **not a guaranteed real-world machine failure probability** and must not be presented as one.",
        "",
        f"- Source CSV: `{source_display}`",
        f"- Source rows: {metrics['dataset_rows']:,}",
        f"- Training rows: {metrics['training_rows']:,}",
        f"- Held-out test rows: {metrics['test_rows']:,} ({metrics['test_failure_rows']} failures)",
        f"- Target: `{TARGET_COLUMN}`",
        f"- Model: Random Forest with sigmoid calibration using {CALIBRATION_FOLDS}-fold stratified cross-validation on training data",
        "- Class imbalance: `class_weight='balanced_subsample'`",
        f"- Random seed: {random_state}",
        f"- Decision threshold: {metrics['decision_threshold']:.2f} (fixed before test evaluation)",
        f"- scikit-learn version: {sklearn.__version__}",
        "",
        "The train/test split is stratified and random because the source has no machine identifier or timestamp. This is not a temporal, machine-held-out, or external validation.",
        "",
        "## Input handling",
        "",
        "The model uses only `Type` and the five numeric sensor/process features. `UDI`, `Product ID`, and `TWF`, `HDF`, `PWF`, `OSF`, and `RNF` are excluded from model inputs. The primary target remains `Machine failure`; its previously observed 27-row disagreement with the mode flags is not repaired or hidden.",
        "",
        "One-hot encoding and numeric scaling are fit inside the model pipeline. Calibration folds are created only from the training partition; the held-out test partition is used once for the metrics below.",
        "",
        "## Held-out test metrics",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        *[f"| {name} | {value:.4f} |" for name, value in rows],
        "",
        "ROC-AUC and average precision evaluate ranking across score thresholds. Precision, recall, F1, and the confusion matrix use the fixed decision threshold shown above. The Brier score and reliability diagram describe score calibration on this test split; they do not establish calibration on real equipment.",
        "",
        "### Confusion matrix",
        "",
        "| Actual \ Predicted | Healthy (0) | Failure (1) |",
        "| --- | ---: | ---: |",
        f"| Healthy (0) | {matrix[0][0]} | {matrix[0][1]} |",
        f"| Failure (1) | {matrix[1][0]} | {matrix[1][1]} |",
        "",
        f"![Confusion matrix and reliability diagram]({relative_figure})",
        "",
        "## Interpretation and limitations",
        "",
        "- A high accuracy can be achieved by favoring the healthy majority, so failure-class recall, precision, F1, and the confusion matrix must be considered together.",
        "- Threshold changes trade precision against recall and must be selected for an explicitly defined operational cost; this evaluation does not tune the threshold on the test set.",
        "- The source is synthetic, row-level process data. It has no real machine identities, time ordering, or external industrial validation.",
        "- Sigmoid calibration is fitted using training-fold predictions and assessed on the held-out synthetic test split. It does not make the score a real-world probability.",
        "- The mode flags disagree with the primary target for 27 source rows; the classifier learns the primary target as provided.",
        "",
        "## Artifacts",
        "",
        f"- Serialized calibrated pipeline: `{model_display}`",
        "- Metrics JSON: `reports/failure_model_metrics.json`",
        f"- Evaluation figure: `{figure_display}`",
        "",
        "## Reproducing the run",
        "",
        "From the project root in Windows PowerShell:",
        "",
        "```powershell",
        "python -m pip install -r ml_engine/requirements.txt",
        "python -m ml_engine.train_model",
        "python -m unittest discover -s ml_engine/tests -v",
        "```",
        "",
    ]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")


def train_and_evaluate(
    input_path: Path = DEFAULT_DATASET_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    metrics_path: Path = DEFAULT_METRICS_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
    figure_path: Path = DEFAULT_FIGURE_PATH,
    test_size: float = TEST_SIZE,
    threshold: float = DECISION_THRESHOLD,
    random_state: int = MODEL_RANDOM_STATE,
) -> dict[str, Any]:
    """Train on a stratified training partition and evaluate on held-out data."""
    _validate_settings(test_size, threshold)
    frame = load_dataset(input_path)
    features, target = prepare_features_and_target(frame)
    class_counts = target.value_counts()
    if len(class_counts) != 2 or int(class_counts.min()) < CALIBRATION_FOLDS:
        raise ValueError(
            f"At least {CALIBRATION_FOLDS} examples of each target class are "
            "required for stratified calibration."
        )

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        target,
        test_size=test_size,
        stratify=target,
        random_state=random_state,
    )
    if int(y_train.value_counts().min()) < CALIBRATION_FOLDS:
        raise ValueError(
            f"Training data must contain at least {CALIBRATION_FOLDS} examples "
            "of each class for calibration."
        )

    model = _make_model(random_state)
    model.fit(x_train, y_train)
    scores = model.predict_proba(x_test)[:, 1]
    metrics = _calculate_metrics(y_test, scores, threshold)
    metrics.update(
        {
            "dataset_rows": int(len(frame)),
            "training_rows": int(len(x_train)),
            "source_failure_rows": int(target.sum()),
            "model": "RandomForestClassifier with sigmoid calibration",
            "random_state": random_state,
            "test_size": test_size,
            "score_semantics": (
                "Sigmoid-calibrated model score on a synthetic benchmark; "
                "not a guaranteed real-world failure probability."
            ),
        }
    )

    model_path.parent.mkdir(parents=True, exist_ok=True)
    dump(
        {
            "model": model,
            "feature_columns": list(MODEL_FEATURES),
            "target_column": TARGET_COLUMN,
            "decision_threshold": threshold,
            "score_semantics": metrics["score_semantics"],
        },
        model_path,
    )
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    _save_performance_figure(y_test, scores, metrics, figure_path)
    _write_report(
        metrics,
        input_path,
        model_path,
        figure_path,
        random_state,
        report_path,
    )
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--metrics", type=Path, default=DEFAULT_METRICS_PATH)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--figure", type=Path, default=DEFAULT_FIGURE_PATH)
    parser.add_argument("--test-size", type=float, default=TEST_SIZE)
    parser.add_argument("--threshold", type=float, default=DECISION_THRESHOLD)
    parser.add_argument("--random-state", type=int, default=MODEL_RANDOM_STATE)
    args = parser.parse_args()
    metrics = train_and_evaluate(
        input_path=args.input,
        model_path=args.model,
        metrics_path=args.metrics,
        report_path=args.report,
        figure_path=args.figure,
        test_size=args.test_size,
        threshold=args.threshold,
        random_state=args.random_state,
    )
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
