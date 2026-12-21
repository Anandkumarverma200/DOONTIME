import unittest

import pandas as pd

from ml_engine.failure_prediction import (
    DEFAULT_RISK_THRESHOLDS,
    classify_risk,
    predict_failure_risk,
)
from ml_engine.preprocessing import MODEL_FEATURES


class FixedScoreModel:
    def __init__(self, scores):
        self.scores = scores

    def predict_proba(self, features):
        return [[1 - score, score] for score in self.scores[: len(features)]]


def model_bundle(scores):
    return {
        "model": FixedScoreModel(scores),
        "feature_columns": list(MODEL_FEATURES),
        "score_semantics": "test score",
    }


def reading():
    return {
        "Type": "L",
        "Air temperature [K]": 300.0,
        "Process temperature [K]": 310.0,
        "Rotational speed [rpm]": 1500,
        "Torque [Nm]": 40.0,
        "Tool wear [min]": 100,
    }


class FailurePredictionTests(unittest.TestCase):
    def test_risk_categories_follow_configurable_boundaries(self):
        scores = [0.0, 0.299, 0.30, 0.599, 0.60, 0.799, 0.80, 1.0]
        expected = [
            "LOW",
            "LOW",
            "MEDIUM",
            "MEDIUM",
            "HIGH",
            "HIGH",
            "CRITICAL",
            "CRITICAL",
        ]

        self.assertEqual(
            [classify_risk(score) for score in scores],
            expected,
        )
        self.assertEqual(DEFAULT_RISK_THRESHOLDS, (0.30, 0.60, 0.80))
        self.assertEqual(classify_risk(0.5, (0.2, 0.4, 0.9)), "HIGH")

    def test_prediction_validates_and_scores_multiple_readings(self):
        readings = pd.DataFrame([reading(), reading()])
        results = predict_failure_risk(model_bundle([0.25, 0.85]), readings)

        self.assertEqual([item["risk_category"] for item in results], ["LOW", "CRITICAL"])
        self.assertEqual([item["failure_risk_score"] for item in results], [0.25, 0.85])
        self.assertTrue(all(item["score_semantics"] == "test score" for item in results))

    def test_prediction_rejects_target_or_identifier_fields(self):
        invalid_reading = reading()
        invalid_reading["Machine failure"] = 1

        with self.assertRaisesRegex(ValueError, "Unexpected sensor reading fields"):
            predict_failure_risk(model_bundle([0.1]), invalid_reading)

    def test_prediction_rejects_non_finite_measurement(self):
        invalid_reading = reading()
        invalid_reading["Torque [Nm]"] = float("nan")

        with self.assertRaisesRegex(ValueError, "finite values"):
            predict_failure_risk(model_bundle([0.1]), invalid_reading)


if __name__ == "__main__":
    unittest.main()
