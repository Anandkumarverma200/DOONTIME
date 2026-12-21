import unittest
from unittest.mock import patch

from backend.app import create_app
from backend.config import AuthConfig, MaintenanceConfig
from backend.services.auth_service import create_user
from backend.services.repository import InMemoryRepository


SAMPLE_READING = {
    "type": "L",
    "air_temperature_k": 300.0,
    "process_temperature_k": 310.0,
    "rotational_speed_rpm": 1500,
    "torque_nm": 40.0,
    "tool_wear_min": 100,
    "data_source": "simulated",
}


class MachineApiTests(unittest.TestCase):
    def setUp(self):
        self.repository = InMemoryRepository()
        self.app = create_app(
            repository=self.repository,
            auth_config=AuthConfig("test-only-secret-key-with-at-least-32-bytes", 3600),
        )
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        create_user(
            self.repository,
            "admin@example.com",
            "a-long-test-password-123",
            role="admin",
        )
        login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin@example.com",
                "password": "a-long-test-password-123",
            },
        )
        self.auth_headers = {
            "Authorization": f"Bearer {login.json['access_token']}"
        }

    def register_machine(self, machine_id="M001"):
        return self.client.post(
            "/api/v1/machines",
            json={"machine_id": machine_id, "name": "Press 1"},
            headers=self.auth_headers,
        )

    def test_health_reports_database_status_without_authentication(self):
        response = self.client.get("/api/v1/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["storage"], "in-memory, non-persistent")
        self.assertEqual(response.json["database"], "connected")
        self.assertEqual(response.json["ml_predictions"], "integrated")

    def test_health_returns_unavailable_when_repository_is_unreachable(self):
        self.repository.ping = lambda: False

        response = self.client.get("/api/v1/health")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["status"], "unavailable")

    def test_machine_routes_require_authentication(self):
        response = self.client.get("/api/v1/machines")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.json["error"]["code"],
            "authentication_required",
        )

    def test_machine_registration_and_duplicate_conflict(self):
        response = self.register_machine()
        duplicate = self.register_machine()

        self.assertEqual(response.status_code, 201)
        self.assertIn("created_at", response.json)
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.json["error"]["code"], "machine_exists")

    def test_sensor_reading_is_validated_stored_and_labeled(self):
        self.register_machine()
        response = self.client.post(
            "/api/v1/machines/M001/readings",
            json=SAMPLE_READING,
            headers=self.auth_headers,
        )
        history = self.client.get(
            "/api/v1/machines/M001/readings",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["data_source"], "simulated")
        self.assertEqual(response.json["type"], "L")
        self.assertIn("recorded_at", response.json)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json["items"]), 1)

    def test_reading_automatically_creates_prediction_and_anomaly_results(self):
        self.register_machine()
        reading = self.client.post(
            "/api/v1/machines/M001/readings",
            json=SAMPLE_READING,
            headers=self.auth_headers,
        )
        predictions = self.client.get(
            "/api/v1/machines/M001/predictions",
            headers=self.auth_headers,
        )
        anomalies = self.client.get(
            "/api/v1/machines/M001/anomalies",
            headers=self.auth_headers,
        )

        self.assertEqual(reading.status_code, 201)
        self.assertIn("prediction", reading.json)
        self.assertIn("anomaly", reading.json)
        self.assertEqual(predictions.status_code, 200)
        self.assertEqual(len(predictions.json["items"]), 1)
        self.assertEqual(anomalies.status_code, 200)
        self.assertEqual(len(anomalies.json["items"]), 1)

    def test_authenticated_simulation_generates_labeled_reading_and_results(self):
        self.register_machine()
        response = self.client.post(
            "/api/v1/machines/M001/simulate",
            headers=self.auth_headers,
        )
        history = self.client.get(
            "/api/v1/machines/M001/readings",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["data_source"], "simulated")
        self.assertIn("prediction", response.json)
        self.assertIn("anomaly", response.json)
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json["items"]), 1)

    def test_rejects_unknown_fields_and_non_finite_values(self):
        self.register_machine()
        with_extra = {**SAMPLE_READING, "Machine failure": 1}
        extra_response = self.client.post(
            "/api/v1/machines/M001/readings",
            json=with_extra,
            headers=self.auth_headers,
        )
        invalid_value = {**SAMPLE_READING, "torque_nm": float("nan")}
        value_response = self.client.post(
            "/api/v1/machines/M001/readings",
            json=invalid_value,
            headers=self.auth_headers,
        )

        self.assertEqual(extra_response.status_code, 400)
        self.assertEqual(extra_response.json["error"]["code"], "unexpected_fields")
        self.assertEqual(value_response.status_code, 400)
        self.assertEqual(value_response.json["error"]["code"], "invalid_sensor_value")

    def test_rejects_unregistered_machine_and_invalid_source(self):
        unknown = self.client.post(
            "/api/v1/machines/M404/readings",
            json=SAMPLE_READING,
            headers=self.auth_headers,
        )
        self.register_machine()
        invalid_source = self.client.post(
            "/api/v1/machines/M001/readings",
            json={**SAMPLE_READING, "data_source": "unknown"},
            headers=self.auth_headers,
        )

        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(invalid_source.status_code, 400)

    def test_requires_json_and_valid_reading_limit(self):
        self.register_machine()
        no_json = self.client.post(
            "/api/v1/machines/M001/readings",
            data="not json",
            content_type="text/plain",
            headers=self.auth_headers,
        )
        invalid_limit = self.client.get(
            "/api/v1/machines/M001/readings?limit=999",
            headers=self.auth_headers,
        )

        self.assertEqual(no_json.status_code, 415)
        self.assertEqual(no_json.json["error"]["code"], "unsupported_media_type")
        self.assertEqual(invalid_limit.status_code, 400)
        self.assertEqual(invalid_limit.json["error"]["code"], "invalid_limit")

    def test_admin_can_create_operator_but_operator_cannot_create_users(self):
        created = self.client.post(
            "/api/v1/users",
            json={
                "email": "operator@example.com",
                "password": "another-long-password-456",
            },
            headers=self.auth_headers,
        )
        operator_login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "operator@example.com",
                "password": "another-long-password-456",
            },
        )
        operator_headers = {
            "Authorization": f"Bearer {operator_login.json['access_token']}"
        }
        denied = self.client.post(
            "/api/v1/users",
            json={
                "email": "second-operator@example.com",
                "password": "a-further-long-password-789",
            },
            headers=operator_headers,
        )

        self.assertEqual(created.status_code, 201)
        self.assertNotIn("password_hash", created.json["user"])
        self.assertEqual(denied.status_code, 403)

    def test_invalid_credentials_and_tampered_tokens_are_rejected(self):
        bad_login = self.client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "incorrect"},
        )
        response = self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid-token"},
        )

        self.assertEqual(bad_login.status_code, 401)
        self.assertEqual(response.status_code, 401)

    def test_analytics_summary_model_metrics_and_csv_require_authentication(self):
        summary = self.client.get(
            "/api/v1/analytics/summary",
            headers=self.auth_headers,
        )
        metrics = self.client.get(
            "/api/v1/analytics/model-metrics",
            headers=self.auth_headers,
        )
        report = self.client.get(
            "/api/v1/reports/maintenance.csv",
            headers=self.auth_headers,
        )
        denied = self.client.get("/api/v1/analytics/summary")

        self.assertEqual(summary.status_code, 200)
        self.assertIn("registered_machines", summary.json)
        self.assertEqual(metrics.status_code, 200)
        self.assertIn("failure", metrics.json)
        self.assertIn("anomaly", metrics.json)
        self.assertEqual(report.status_code, 200)
        self.assertIn("text/csv", report.headers["Content-Type"])
        self.assertIn("work_order_id", report.text)
        self.assertEqual(denied.status_code, 401)

    def test_work_order_is_created_automatically_and_prevents_duplicates(self):
        app = create_app(
            repository=self.repository,
            auth_config=AuthConfig(
                "test-only-secret-key-with-at-least-32-bytes",
                3600,
            ),
            maintenance_config=MaintenanceConfig(work_order_threshold=0.0),
        )
        app.config["TESTING"] = True
        client = app.test_client()
        self.register_machine()

        first = client.post(
            "/api/v1/machines/M001/readings",
            json=SAMPLE_READING,
            headers=self.auth_headers,
        )
        second = client.post(
            "/api/v1/machines/M001/readings",
            json=SAMPLE_READING,
            headers=self.auth_headers,
        )
        work_orders = client.get(
            "/api/v1/work-orders",
            headers=self.auth_headers,
        )

        self.assertEqual(first.status_code, 201)
        self.assertIsNotNone(first.json["work_order"])
        self.assertIsNone(second.json["work_order"])
        self.assertEqual(work_orders.status_code, 200)
        self.assertEqual(len(work_orders.json["items"]), 1)

    def test_work_order_status_can_transition_to_completed(self):
        app = create_app(
            repository=self.repository,
            auth_config=AuthConfig(
                "test-only-secret-key-with-at-least-32-bytes",
                3600,
            ),
            maintenance_config=MaintenanceConfig(work_order_threshold=0.0),
        )
        app.config["TESTING"] = True
        client = app.test_client()
        self.register_machine()
        reading = client.post(
            "/api/v1/machines/M001/readings",
            json=SAMPLE_READING,
            headers=self.auth_headers,
        )
        work_order_id = reading.json["work_order"]["work_order_id"]

        started = client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "in_progress"},
            headers=self.auth_headers,
        )
        completed = client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "completed"},
            headers=self.auth_headers,
        )
        invalid = client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "closed"},
            headers=self.auth_headers,
        )

        self.assertEqual(started.status_code, 200)
        self.assertEqual(started.json["status"], "in_progress")
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.json["status"], "completed")
        self.assertEqual(invalid.status_code, 400)

    def test_application_does_not_fall_back_to_volatile_storage(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "DOONTIME_DB_USER"):
                create_app(
                    auth_config=AuthConfig(
                        "test-only-secret-key-with-at-least-32-bytes",
                        3600,
                    )
                )


if __name__ == "__main__":
    unittest.main()
