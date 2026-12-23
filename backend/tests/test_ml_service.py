import unittest
from unittest.mock import patch

from backend.services import ml_service


def _backend_reading():
    return {
        "machine_id": "machine-1",
        "reading_id": "reading-1",
        "type": "M",
        "air_temperature_k": 301.5,
        "process_temperature_k": 311.2,
        "rotational_speed_rpm": 1520,
        "torque_nm": 41.7,
        "tool_wear_min": 104,
        "data_source": "sensor",
    }


class MlServiceTests(unittest.TestCase):
    def setUp(self):
        ml_service._failure_bundle = None
        ml_service._anomaly_bundle = None

    def tearDown(self):
        ml_service._failure_bundle = None
        ml_service._anomaly_bundle = None

    def test_sensor_fields_map_to_models_and_existing_response_shape(self):
        failure_bundle = {"model": "failure"}
        anomaly_bundle = {"model": "anomaly"}
        failure_result = {
            "failure_risk_score": 0.63,
            "risk_category": "HIGH",
            "score_semantics": "synthetic benchmark score",
        }
        anomaly_result = {
            "anomaly_score": -0.02,
            "is_anomaly": True,
            "severity": "HIGH",
            "range_flags": ["Torque [Nm]"],
            "recommended_action": "Review readings.",
            "score_semantics": "Isolation Forest score",
        }
        reading = _backend_reading()
        expected_failure_features = {
            "Type": "M",
            "Air temperature [K]": 301.5,
            "Process temperature [K]": 311.2,
            "Rotational speed [rpm]": 1520,
            "Torque [Nm]": 41.7,
            "Tool wear [min]": 104,
        }
        expected_anomaly_features = {
            key: value
            for key, value in expected_failure_features.items()
            if key != "Type"
        }

        with (
            patch.object(ml_service, "load_failure_model", return_value=failure_bundle),
            patch.object(ml_service, "load_anomaly_model", return_value=anomaly_bundle),
            patch.object(
                ml_service,
                "predict_failure_risk",
                return_value=[failure_result],
            ) as predict_failure,
            patch.object(
                ml_service,
                "detect_anomalies",
                return_value=[anomaly_result],
            ) as detect_anomaly,
        ):
            result = ml_service.analyze_reading(reading)

        predict_failure.assert_called_once_with(failure_bundle, expected_failure_features)
        detect_anomaly.assert_called_once_with(anomaly_bundle, expected_anomaly_features)
        self.assertEqual(
            result,
            {
                "prediction": {
                    "model_version": ml_service.MODEL_VERSION,
                    "risk_score": 0.63,
                    "risk_category": "HIGH",
                    "score_semantics": "synthetic benchmark score",
                },
                "anomaly": {
                    "model_version": ml_service.ANOMALY_MODEL_VERSION,
                    "anomaly_score": -0.02,
                    "is_anomaly": True,
                    "severity": "HIGH",
                    "range_flags": ["Torque [Nm]"],
                    "recommended_action": "Review readings.",
                    "score_semantics": "Isolation Forest score",
                },
            },
        )

    def test_inference_exception_is_logged_and_propagated(self):
        with (
            patch.object(ml_service, "load_failure_model", return_value={"model": "failure"}),
            patch.object(ml_service, "load_anomaly_model", return_value={"model": "anomaly"}),
            patch.object(
                ml_service,
                "predict_failure_risk",
                side_effect=ValueError("invalid model output"),
            ),
            self.assertLogs(ml_service.LOGGER, level="ERROR"),
        ):
            with self.assertRaisesRegex(ValueError, "invalid model output"):
                ml_service.analyze_reading(_backend_reading())


if __name__ == "__main__":
    unittest.main()
