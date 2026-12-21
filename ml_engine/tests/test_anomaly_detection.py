import unittest

import numpy as np
import pandas as pd

from ml_engine.anomaly_detection import (
    detect_anomalies,
    fit_anomaly_detector,
)
from ml_engine.preprocessing import NUMERIC_FEATURES


def normal_readings(rows=120):
    random = np.random.default_rng(42)
    values = random.normal(size=(rows, len(NUMERIC_FEATURES)))
    return pd.DataFrame(values, columns=NUMERIC_FEATURES)


class AnomalyDetectionTests(unittest.TestCase):
    def test_isolation_forest_flags_extreme_sensor_pattern(self):
        training = normal_readings()
        model_bundle = fit_anomaly_detector(training, contamination=0.05)
        unusual = pd.DataFrame(
            [[12.0] * len(NUMERIC_FEATURES)],
            columns=NUMERIC_FEATURES,
        )

        result = detect_anomalies(model_bundle, unusual)[0]

        self.assertTrue(result["is_anomaly"])
        self.assertIn(result["severity"], {"MEDIUM", "HIGH", "CRITICAL"})
        self.assertEqual(len(result["range_flags"]), len(NUMERIC_FEATURES))
        self.assertEqual(len(result["sensor_readings"]), len(NUMERIC_FEATURES))

    def test_detector_reports_normal_reading_as_not_flagged(self):
        training = normal_readings()
        model_bundle = fit_anomaly_detector(training, contamination=0.05)
        results = detect_anomalies(model_bundle, training.iloc[[0]])

        self.assertEqual(len(results), 1)
        self.assertFalse(results[0]["is_anomaly"])
        self.assertEqual(results[0]["severity"], "NONE")

    def test_input_rejects_target_leakage_and_non_finite_values(self):
        training = normal_readings()
        model_bundle = fit_anomaly_detector(training, contamination=0.05)
        invalid_reading = training.iloc[[0]].copy()
        invalid_reading["Machine failure"] = 1

        with self.assertRaisesRegex(ValueError, "Unexpected sensor reading fields"):
            detect_anomalies(model_bundle, invalid_reading)

        invalid_reading = training.iloc[[0]].copy()
        invalid_reading.loc[:, NUMERIC_FEATURES[0]] = float("inf")
        with self.assertRaisesRegex(ValueError, "finite values"):
            detect_anomalies(model_bundle, invalid_reading)

    def test_contamination_must_be_in_valid_range(self):
        with self.assertRaisesRegex(ValueError, "contamination"):
            fit_anomaly_detector(normal_readings(), contamination=0)


if __name__ == "__main__":
    unittest.main()
