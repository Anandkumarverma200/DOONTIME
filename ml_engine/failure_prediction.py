"""Load the trained model and score sensor readings."""

from pathlib import Path
from typing import Mapping, Sequence, Union

import numpy as np
import pandas as pd
from joblib import load

from ml_engine.preprocessing import MODEL_FEATURES, NUMERIC_FEATURES
from ml_engine.train_model import DEFAULT_MODEL_PATH


DEFAULT_RISK_THRESHOLDS = (0.30, 0.60, 0.80)
SCORE_SEMANTICS = (
    "Sigmoid-calibrated model score on a synthetic benchmark; "
    "not a guaranteed real-world failure probability."
)


def load_failure_model(path: Union[str, Path] = DEFAULT_MODEL_PATH) -> dict:
    """Load a joblib model bundle produced by the training command."""
    model_path = Path(path)
    if not model_path.is_file():
        raise FileNotFoundError(f"Trained model was not found: {model_path}")
    bundle = load(model_path)
    if not isinstance(bundle, dict) or not {"model", "feature_columns"} <= bundle.keys():
        raise ValueError(f"Model artifact has an invalid bundle format: {model_path}")
    if tuple(bundle["feature_columns"]) != MODEL_FEATURES:
        raise ValueError("Model artifact feature schema does not match this application.")
    return bundle


def _validate_readings(readings: Union[Mapping[str, object], pd.DataFrame]) -> pd.DataFrame:
    if isinstance(readings, Mapping):
        frame = pd.DataFrame([readings])
    elif isinstance(readings, pd.DataFrame):
        frame = readings.copy()
    else:
        raise TypeError("readings must be a mapping or pandas DataFrame.")

    missing_columns = [column for column in MODEL_FEATURES if column not in frame.columns]
    extra_columns = [column for column in frame.columns if column not in MODEL_FEATURES]
    if missing_columns:
        raise ValueError(f"Sensor readings are missing required features: {missing_columns}")
    if extra_columns:
        raise ValueError(f"Unexpected sensor reading fields: {extra_columns}")
    if frame.empty:
        raise ValueError("At least one sensor reading is required.")

    frame = frame.loc[:, list(MODEL_FEATURES)].copy()
    for column in NUMERIC_FEATURES:
        try:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        except (TypeError, ValueError) as error:
            raise ValueError(f"Sensor feature {column!r} must be numeric.") from error
        if frame[column].isna().any() or not np.isfinite(frame[column].to_numpy(dtype=float)).all():
            raise ValueError(f"Sensor feature {column!r} must contain finite values.")
    if frame["Type"].isna().any() or frame["Type"].astype(str).str.strip().eq("").any():
        raise ValueError("Sensor feature 'Type' must contain non-empty values.")
    return frame


def _validate_thresholds(thresholds: Sequence[float]) -> tuple[float, float, float]:
    if len(thresholds) != 3:
        raise ValueError("Exactly three risk thresholds are required.")
    values = tuple(float(value) for value in thresholds)
    if not all(0 <= value <= 1 for value in values):
        raise ValueError("Risk thresholds must be between 0 and 1.")
    if not values[0] < values[1] < values[2]:
        raise ValueError("Risk thresholds must be strictly increasing.")
    return values


def classify_risk(
    score: float,
    thresholds: Sequence[float] = DEFAULT_RISK_THRESHOLDS,
) -> str:
    """Map a model score to a configurable display category."""
    low_medium, medium_high, high_critical = _validate_thresholds(thresholds)
    if not np.isfinite(score) or not 0 <= score <= 1:
        raise ValueError("Model score must be finite and between 0 and 1.")
    if score < low_medium:
        return "LOW"
    if score < medium_high:
        return "MEDIUM"
    if score < high_critical:
        return "HIGH"
    return "CRITICAL"


def predict_failure_risk(
    model_bundle: dict,
    readings: Union[Mapping[str, object], pd.DataFrame],
    thresholds: Sequence[float] = DEFAULT_RISK_THRESHOLDS,
) -> list[dict[str, Union[float, str]]]:
    """Return calibrated benchmark scores and risk labels for sensor readings."""
    threshold_values = _validate_thresholds(thresholds)
    features = _validate_readings(readings)
    if tuple(model_bundle.get("feature_columns", ())) != MODEL_FEATURES:
        raise ValueError("Model artifact feature schema does not match this application.")
    model = model_bundle.get("model")
    if model is None or not hasattr(model, "predict_proba"):
        raise ValueError("Model artifact does not contain a probability-capable model.")

    scores = np.asarray(model.predict_proba(features))[:, 1]
    if len(scores) != len(features):
        raise ValueError("Model returned an unexpected number of scores.")
    results: list[dict[str, Union[float, str]]] = []
    for score in scores:
        numeric_score = float(score)
        if not np.isfinite(numeric_score) or not 0 <= numeric_score <= 1:
            raise ValueError("Model returned a non-finite score outside [0, 1].")
        results.append(
            {
                "failure_risk_score": numeric_score,
                "risk_category": classify_risk(numeric_score, threshold_values),
                "score_semantics": model_bundle.get("score_semantics", SCORE_SEMANTICS),
            }
        )
    return results
