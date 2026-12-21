"""Application boundary for failure and anomaly model inference."""

import logging
from pathlib import Path
from typing import Any

from ml_engine.anomaly_detection import detect_anomalies, load_anomaly_model
from ml_engine.failure_prediction import (
    load_failure_model,
    predict_failure_risk,
)

LOGGER = logging.getLogger(__name__)


MODEL_VERSION = "ai4i-rf-v1"
ANOMALY_MODEL_VERSION = "ai4i-iforest-v1"
PROJECT_ROOT = Path(__file__).resolve().parents[2]

_failure_bundle = None
_anomaly_bundle = None


def analyze_reading(reading: dict[str, Any]) -> dict[str, Any]:
    global _failure_bundle, _anomaly_bundle
    try:
        if _failure_bundle is None:
            _failure_bundle = load_failure_model(
                PROJECT_ROOT / "ml_engine" / "models" / "failure_model.joblib"
            )
        if _anomaly_bundle is None:
            _anomaly_bundle = load_anomaly_model(
                PROJECT_ROOT / "ml_engine" / "models" / "anomaly_detector.joblib"
            )

        failure_features = {
            "Type": reading["type"],
            "Air temperature [K]": reading["air_temperature_k"],
            "Process temperature [K]": reading["process_temperature_k"],
            "Rotational speed [rpm]": reading["rotational_speed_rpm"],
            "Torque [Nm]": reading["torque_nm"],
            "Tool wear [min]": reading["tool_wear_min"],
        }
        anomaly_features = {
            "Air temperature [K]": reading["air_temperature_k"],
            "Process temperature [K]": reading["process_temperature_k"],
            "Rotational speed [rpm]": reading["rotational_speed_rpm"],
            "Torque [Nm]": reading["torque_nm"],
            "Tool wear [min]": reading["tool_wear_min"],
        }

        failure = predict_failure_risk(_failure_bundle, failure_features)[0]
        anomaly = detect_anomalies(_anomaly_bundle, anomaly_features)[0]
        return {
            "prediction": {
                "model_version": MODEL_VERSION,
                "risk_score": failure["failure_risk_score"],
                "risk_category": failure["risk_category"],
                "score_semantics": failure["score_semantics"],
            },
            "anomaly": {
                "model_version": ANOMALY_MODEL_VERSION,
                "anomaly_score": anomaly["anomaly_score"],
                "is_anomaly": anomaly["is_anomaly"],
                "severity": anomaly["severity"],
                "range_flags": anomaly["range_flags"],
                "recommended_action": anomaly["recommended_action"],
                "score_semantics": anomaly["score_semantics"],
            },
        }
    except Exception:
        LOGGER.exception("ML inference failed for a submitted sensor reading")
        raise
