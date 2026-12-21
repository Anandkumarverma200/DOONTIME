"""Fit an Isolation Forest and flag unusual sensor operating patterns."""

import argparse
import json
import os
from pathlib import Path
from typing import Any, Mapping, Union

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from joblib import dump, load
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml_engine.preprocessing import DEFAULT_DATASET_PATH, NUMERIC_FEATURES, load_dataset


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml_engine" / "models" / "anomaly_detector.joblib"
DEFAULT_METRICS_PATH = PROJECT_ROOT / "reports" / "anomaly_metrics.json"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "docs" / "phase4_anomaly_evaluation.md"
DEFAULT_FIGURE_PATH = PROJECT_ROOT / "reports" / "anomaly_score_distribution.png"

DEFAULT_CONTAMINATION = 0.03
DEFAULT_RANDOM_STATE = 42
DEFAULT_ESTIMATORS = 300
SEVERITY_QUANTILES = (0.005, 0.02)
RANGE_QUANTILES = (0.01, 0.99)
SCORE_SEMANTICS = (
    "Isolation Forest decision score; lower values indicate more unusual "
    "patterns and are not failure probabilities."
)


def _validate_contamination(contamination: float) -> float:
    value = float(contamination)
    if not np.isfinite(value) or not 0 < value <= 0.5:
        raise ValueError("contamination must be greater than 0 and at most 0.5.")
    return value


def _validate_sensor_frame(
    readings: Union[Mapping[str, object], pd.DataFrame],
) -> pd.DataFrame:
    if isinstance(readings, Mapping):
        frame = pd.DataFrame([readings])
    elif isinstance(readings, pd.DataFrame):
        frame = readings.copy()
    else:
        raise TypeError("Sensor readings must be a mapping or pandas DataFrame.")

    missing_columns = [column for column in NUMERIC_FEATURES if column not in frame.columns]
    extra_columns = [column for column in frame.columns if column not in NUMERIC_FEATURES]
    if missing_columns:
        raise ValueError(f"Sensor readings are missing required features: {missing_columns}")
    if extra_columns:
        raise ValueError(f"Unexpected sensor reading fields: {extra_columns}")
    if frame.empty:
        raise ValueError("At least one sensor reading is required.")

    frame = frame.loc[:, list(NUMERIC_FEATURES)].copy()
    for column in NUMERIC_FEATURES:
        try:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        except (TypeError, ValueError) as error:
            raise ValueError(f"Sensor feature {column!r} must be numeric.") from error
        values = frame[column].to_numpy(dtype=float)
        if not np.isfinite(values).all():
            raise ValueError(f"Sensor feature {column!r} must contain finite values.")
    return frame


def _build_detector(contamination: float, random_state: int) -> Pipeline:
    return Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "isolation_forest",
                IsolationForest(
                    n_estimators=DEFAULT_ESTIMATORS,
                    contamination=contamination,
                    random_state=random_state,
                    n_jobs=-1,
                ),
            ),
        ]
    )


def fit_anomaly_detector(
    readings: Union[Mapping[str, object], pd.DataFrame],
    contamination: float = DEFAULT_CONTAMINATION,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    """Fit the unsupervised detector using only the five measured features."""
    contamination_value = _validate_contamination(contamination)
    features = _validate_sensor_frame(readings)
    if len(features) < 10:
        raise ValueError("At least 10 sensor rows are required to fit the detector.")

    model = _build_detector(contamination_value, random_state)
    model.fit(features)
    training_scores = np.asarray(model.decision_function(features), dtype=float)
    severity_cutoffs = np.quantile(training_scores, SEVERITY_QUANTILES)
    range_bounds = {
        column: (
            float(features[column].quantile(RANGE_QUANTILES[0])),
            float(features[column].quantile(RANGE_QUANTILES[1])),
        )
        for column in NUMERIC_FEATURES
    }
    return {
        "model": model,
        "feature_columns": list(NUMERIC_FEATURES),
        "contamination": contamination_value,
        "random_state": random_state,
        "severity_quantiles": list(SEVERITY_QUANTILES),
        "severity_cutoffs": [float(value) for value in severity_cutoffs],
        "range_quantiles": list(RANGE_QUANTILES),
        "range_bounds": range_bounds,
        "score_semantics": SCORE_SEMANTICS,
    }


def _validate_bundle(model_bundle: dict[str, Any]) -> None:
    if not isinstance(model_bundle, dict):
        raise ValueError("Anomaly model artifact has an invalid bundle format.")
    if tuple(model_bundle.get("feature_columns", ())) != NUMERIC_FEATURES:
        raise ValueError("Anomaly model feature schema does not match this application.")
    if not {"model", "severity_cutoffs", "range_bounds"} <= model_bundle.keys():
        raise ValueError("Anomaly model artifact is missing required metadata.")


def load_anomaly_model(path: Union[str, Path] = DEFAULT_MODEL_PATH) -> dict[str, Any]:
    """Load a persisted Isolation Forest bundle."""
    model_path = Path(path)
    if not model_path.is_file():
        raise FileNotFoundError(f"Anomaly model was not found: {model_path}")
    model_bundle = load(model_path)
    _validate_bundle(model_bundle)
    return model_bundle


def detect_anomalies(
    model_bundle: dict[str, Any],
    readings: Union[Mapping[str, object], pd.DataFrame],
) -> list[dict[str, Any]]:
    """Score sensor rows and return model flags plus relative severity hints."""
    _validate_bundle(model_bundle)
    features = _validate_sensor_frame(readings)
    model = model_bundle["model"]
    scores = np.asarray(model.decision_function(features), dtype=float)
    predictions = np.asarray(model.predict(features))
    if len(scores) != len(features) or len(predictions) != len(features):
        raise ValueError("Anomaly detector returned an unexpected number of results.")

    critical_cutoff, high_cutoff = model_bundle["severity_cutoffs"]
    results = []
    for index, (_, row) in enumerate(features.iterrows()):
        score = float(scores[index])
        if not np.isfinite(score):
            raise ValueError("Anomaly detector returned a non-finite decision score.")
        is_anomaly = bool(predictions[index] == -1)
        if is_anomaly and score <= critical_cutoff:
            severity = "CRITICAL"
        elif is_anomaly and score <= high_cutoff:
            severity = "HIGH"
        elif is_anomaly:
            severity = "MEDIUM"
        else:
            severity = "NONE"

        range_flags = [
            column
            for column in NUMERIC_FEATURES
            if row[column] < model_bundle["range_bounds"][column][0]
            or row[column] > model_bundle["range_bounds"][column][1]
        ]
        if not is_anomaly:
            action = "Continue routine monitoring."
        elif range_flags:
            action = (
                "Verify flagged sensor readings and calibration; inspect the "
                "machine operating conditions."
            )
        else:
            action = (
                "Review the combined sensor pattern and confirm readings; inspect "
                "operating conditions if the pattern persists."
            )

        results.append(
            {
                "is_anomaly": is_anomaly,
                "anomaly_score": score,
                "severity": severity,
                "sensor_readings": {
                    column: float(row[column]) for column in NUMERIC_FEATURES
                },
                "range_flags": range_flags,
                "recommended_action": action,
                "score_semantics": model_bundle.get("score_semantics", SCORE_SEMANTICS),
            }
        )
    return results


def _save_score_figure(
    scores: np.ndarray,
    model: Pipeline,
    path: Path,
) -> None:
    boundary = float(model.named_steps["isolation_forest"].offset_)
    figure, axis = plt.subplots(figsize=(9, 4.5))
    axis.hist(scores, bins=40, color="#378add", edgecolor="white")
    axis.axvline(boundary, color="#e05252", linestyle="--", label="Anomaly boundary")
    axis.set_title("Isolation Forest decision scores (training observations)")
    axis.set_xlabel("Decision score (lower values are more unusual)")
    axis.set_ylabel("Rows")
    axis.legend()
    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)


def _write_report(
    metrics: dict[str, Any],
    model_path: Path,
    figure_path: Path,
    report_path: Path,
) -> None:
    relative_figure = Path(
        os.path.relpath(figure_path.resolve(), report_path.parent.resolve())
    ).as_posix()
    relative_model = Path(os.path.relpath(model_path.resolve(), PROJECT_ROOT)).as_posix()
    relative_figure_artifact = Path(
        os.path.relpath(figure_path.resolve(), PROJECT_ROOT)
    ).as_posix()
    severity_rows = [
        ("CRITICAL", metrics["severity_counts"]["CRITICAL"]),
        ("HIGH", metrics["severity_counts"]["HIGH"]),
        ("MEDIUM", metrics["severity_counts"]["MEDIUM"]),
        ("Not flagged", metrics["severity_counts"]["NONE"]),
    ]
    lines = [
        "# Phase 4: Anomaly Detection",
        "",
        "## Method and scope",
        "",
        "An Isolation Forest is fit without using `Machine failure` or any failure-mode labels. It identifies unusual multivariate sensor patterns; it does not predict equipment failure, and an anomaly does not imply imminent failure.",
        "",
        "- Dataset: AI4I 2020 synthetic process observations",
        f"- Rows used to fit and summarize this detector: {metrics['rows']:,}",
        "- Features: five numeric sensor/process measurements only",
        "- Preprocessing: `StandardScaler` fitted on these observations inside a pipeline",
        "- Isolation Forest: 300 trees, random seed 42",
        f"- Contamination setting: {metrics['contamination']:.3f}",
        "- Score: `decision_function`; lower values are more unusual, and values below zero are flagged",
        "",
        "The contamination setting controls the estimator's training-score cutoff; it is not a measured real-world anomaly rate, failure rate, or calibrated probability. Counts below describe the same observations used to fit the unsupervised model, so they are descriptive and not validation metrics.",
        "",
        "## In-sample detection summary",
        "",
        f"- Flagged rows: **{metrics['flagged_rows']:,} / {metrics['rows']:,} ({metrics['flagged_fraction']:.2%})**",
        "",
        "| Relative severity | Rows |",
        "| --- | ---: |",
        *[f"| {severity} | {count} |" for severity, count in severity_rows],
        "",
        "Severity is a relative display heuristic based on the training decision-score distribution: CRITICAL is at or below its 0.5th percentile, HIGH is at or below its 2nd percentile, and other flagged observations are MEDIUM. It is not a maintenance urgency guarantee.",
        "",
        f"![Training decision score distribution]({relative_figure})",
        "",
        "## Reading-level output",
        "",
        "The inference helper returns the anomaly flag, decision score, relative severity, all five sensor readings, univariate range flags, and a cautious recommended action. Range flags indicate values outside the fitted 1st–99th percentile bounds; they are descriptive only and do not explain all multivariate Isolation Forest decisions. Machine IDs and timestamps must be supplied by a future live-data integration because the source dataset contains neither.",
        "",
        "## Limitations",
        "",
        "- The source contains no ground-truth anomaly labels. Precision, recall, and anomaly-detection accuracy cannot be calculated from this dataset.",
        "- The model is fit on synthetic, row-level historical observations, not live machinery; score distributions may change on real machines or different operating regimes.",
        "- Isolation Forest anomaly flags and Random Forest failure estimates are separate outputs. Do not equate unusual behavior with a predicted failure.",
        "- Validate thresholds, alerts, and severity with domain experts and real operational data before using them for maintenance decisions.",
        "",
        "## Artifacts",
        "",
        f"- Serialized detector: `{relative_model}`",
        "- Summary JSON: `reports/anomaly_metrics.json`",
        f"- Score distribution: `{relative_figure_artifact}`",
        "",
        "## Reproducing the run",
        "",
        "From the project root in Windows PowerShell:",
        "",
        "```powershell",
        "python -m pip install -r ml_engine/requirements.txt",
        "python -m ml_engine.anomaly_detection",
        "python -m unittest discover -s ml_engine/tests -v",
        "```",
        "",
    ]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines), encoding="utf-8")


def train_and_report(
    input_path: Path = DEFAULT_DATASET_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    metrics_path: Path = DEFAULT_METRICS_PATH,
    report_path: Path = DEFAULT_REPORT_PATH,
    figure_path: Path = DEFAULT_FIGURE_PATH,
    contamination: float = DEFAULT_CONTAMINATION,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> dict[str, Any]:
    """Fit on source sensor columns, persist the detector, and report flags."""
    source = load_dataset(input_path)
    features = _validate_sensor_frame(source.loc[:, list(NUMERIC_FEATURES)])
    model_bundle = fit_anomaly_detector(
        features,
        contamination=contamination,
        random_state=random_state,
    )
    model = model_bundle["model"]
    scores = np.asarray(model.decision_function(features), dtype=float)
    results = detect_anomalies(model_bundle, features)
    severity_counts = {
        severity: sum(result["severity"] == severity for result in results)
        for severity in ("CRITICAL", "HIGH", "MEDIUM", "NONE")
    }
    flagged_rows = sum(result["is_anomaly"] for result in results)
    metrics = {
        "rows": len(features),
        "flagged_rows": int(flagged_rows),
        "flagged_fraction": float(flagged_rows / len(features)),
        "contamination": model_bundle["contamination"],
        "severity_counts": severity_counts,
        "score_semantics": SCORE_SEMANTICS,
        "validation_status": (
            "In-sample descriptive counts only; no ground-truth anomaly labels."
        ),
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    dump(model_bundle, model_path)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    _save_score_figure(scores, model, figure_path)
    _write_report(metrics, model_path, figure_path, report_path)
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--metrics", type=Path, default=DEFAULT_METRICS_PATH)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--figure", type=Path, default=DEFAULT_FIGURE_PATH)
    parser.add_argument("--contamination", type=float, default=DEFAULT_CONTAMINATION)
    parser.add_argument("--random-state", type=int, default=DEFAULT_RANDOM_STATE)
    args = parser.parse_args()
    metrics = train_and_report(
        input_path=args.input,
        model_path=args.model,
        metrics_path=args.metrics,
        report_path=args.report,
        figure_path=args.figure,
        contamination=args.contamination,
        random_state=args.random_state,
    )
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
