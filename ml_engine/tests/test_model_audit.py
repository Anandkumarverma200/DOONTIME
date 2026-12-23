import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from ml_engine.anomaly_detection import (
    DEFAULT_MODEL_PATH as DEFAULT_ANOMALY_MODEL_PATH,
    detect_anomalies,
    fit_anomaly_detector,
    load_anomaly_model,
)
from ml_engine.failure_prediction import (
    DEFAULT_RISK_THRESHOLDS,
    load_failure_model,
    predict_failure_risk,
)
from ml_engine.preprocessing import MODEL_FEATURES, NUMERIC_FEATURES
from ml_engine.train_model import DEFAULT_MODEL_PATH as DEFAULT_FAILURE_MODEL_PATH


def _reading():
    return {
        "Type": "L",
        "Air temperature [K]": 300.0,
        "Process temperature [K]": 310.0,
        "Rotational speed [rpm]": 1500,
        "Torque [Nm]": 40.0,
        "Tool wear [min]": 100,
    }


class NonFiniteProbabilityModel:
    def predict_proba(self, features):
        return np.tile([0.5, np.nan], (len(features), 1))


class ModelAuditTests(unittest.TestCase):
    def test_saved_model_bundles_load_and_score_valid_sensor_values(self):
        failure_bundle = load_failure_model(DEFAULT_FAILURE_MODEL_PATH)
        anomaly_bundle = load_anomaly_model(DEFAULT_ANOMALY_MODEL_PATH)
        reading = _reading()

        failure_result = predict_failure_risk(failure_bundle, reading)[0]
        anomaly_result = detect_anomalies(
            anomaly_bundle,
            {column: reading[column] for column in NUMERIC_FEATURES},
        )[0]

        self.assertEqual(tuple(failure_bundle["feature_columns"]), MODEL_FEATURES)
        self.assertEqual(failure_bundle["target_column"], "Machine failure")
        self.assertEqual(failure_bundle["decision_threshold"], 0.5)
        self.assertEqual(tuple(anomaly_bundle["feature_columns"]), NUMERIC_FEATURES)
        self.assertIn(failure_result["risk_category"], {"LOW", "MEDIUM", "HIGH", "CRITICAL"})
        self.assertTrue(np.isfinite(failure_result["failure_risk_score"]))
        self.assertIn(anomaly_result["severity"], {"NONE", "MEDIUM", "HIGH", "CRITICAL"})
        self.assertTrue(np.isfinite(anomaly_result["anomaly_score"]))

    def test_missing_saved_models_raise_file_not_found(self):
        with tempfile.TemporaryDirectory() as directory:
            failure_path = Path(directory) / "missing-failure.joblib"
            anomaly_path = Path(directory) / "missing-anomaly.joblib"

            with self.assertRaises(FileNotFoundError):
                load_failure_model(failure_path)
            with self.assertRaises(FileNotFoundError):
                load_anomaly_model(anomaly_path)

    def test_corrupted_saved_models_raise_instead_of_falling_back(self):
        with tempfile.TemporaryDirectory() as directory:
            failure_path = Path(directory) / "corrupted-failure.joblib"
            anomaly_path = Path(directory) / "corrupted-anomaly.joblib"
            failure_path.write_bytes(b"corrupted model artifact")
            anomaly_path.write_bytes(b"corrupted model artifact")

            with self.assertRaises(ModuleNotFoundError):
                load_failure_model(failure_path)
            with self.assertRaises(ModuleNotFoundError):
                load_anomaly_model(anomaly_path)

    def test_failure_prediction_rejects_non_finite_probability(self):
        bundle = {
            "model": NonFiniteProbabilityModel(),
            "feature_columns": list(MODEL_FEATURES),
        }

        with self.assertRaisesRegex(ValueError, "non-finite score"):
            predict_failure_risk(bundle, _reading(), DEFAULT_RISK_THRESHOLDS)

    def test_anomaly_detection_rejects_non_finite_decision_score(self):
        random = np.random.default_rng(42)
        training = pd.DataFrame(
            random.normal(size=(20, len(NUMERIC_FEATURES))),
            columns=NUMERIC_FEATURES,
        )
        model_bundle = fit_anomaly_detector(training, contamination=0.05)
        with patch.object(
            model_bundle["model"],
            "decision_function",
            return_value=np.array([np.nan]),
        ):
            with self.assertRaisesRegex(ValueError, "non-finite decision score"):
                detect_anomalies(model_bundle, training.iloc[[0]])


if __name__ == "__main__":
    unittest.main()
