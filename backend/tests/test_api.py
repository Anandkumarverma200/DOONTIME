import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from backend.app import create_app
from backend.config import AuthConfig, MaintenanceConfig
from backend.services.auth_service import create_user
from backend.services.auth_service import AuthManager
from backend.services.errors import ApiError
from itsdangerous import SignatureExpired
from backend.services.repository import InMemoryRepository
from backend.services.machine_service import record_sensor_reading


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

    def test_configured_cors_origin_and_security_headers_are_added(self):
        with patch.dict(
            "os.environ",
            {"DOONTIME_ALLOWED_ORIGINS": "http://127.0.0.1:5173"},
        ):
            app = create_app(
                repository=self.repository,
                auth_config=AuthConfig("test-only-secret-key-with-at-least-32-bytes", 3600),
            )
            app.config["TESTING"] = True
            client = app.test_client()
            response = client.get(
                "/api/v1/health",
                headers={"Origin": "http://127.0.0.1:5173"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers["Access-Control-Allow-Origin"],
            "http://127.0.0.1:5173",
        )
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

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

    def test_inactive_account_cannot_login_or_use_existing_token(self):
        inactive_email = "inactive@example.com"
        create_user(
            self.repository,
            inactive_email,
            "inactive-user-password-123",
            role="operator",
        )
        inactive_login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": inactive_email,
                "password": "inactive-user-password-123",
            },
        )
        inactive_token = inactive_login.json["access_token"]
        inactive_user = self.repository.get_user_by_email(inactive_email)
        inactive_user["is_active"] = False
        inactive_user_id = inactive_user["user_id"]
        self.repository._users_by_id[inactive_user_id] = inactive_user

        protected = self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {inactive_token}"},
        )

        self.assertEqual(inactive_login.status_code, 200)
        self.assertEqual(protected.status_code, 401)
        self.assertEqual(protected.json["error"]["code"], "invalid_token")

    def test_missing_and_invalid_bearer_tokens_are_rejected(self):
        missing = self.client.get("/api/v1/machines")
        invalid = self.client.get(
            "/api/v1/machines",
            headers={"Authorization": "Bearer invalid-token"},
        )

        self.assertEqual(missing.status_code, 401)
        self.assertEqual(missing.json["error"]["code"], "authentication_required")
        self.assertEqual(invalid.status_code, 401)

    def test_logout_revokes_session_and_new_session_survives_app_recreation(self):
        first_login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin@example.com",
                "password": "a-long-test-password-123",
            },
        )
        first_token = first_login.json["access_token"]
        first_headers = {"Authorization": f"Bearer {first_token}"}

        authenticated = self.client.get("/api/v1/auth/me", headers=first_headers)
        logout = self.client.post("/api/v1/auth/logout", headers=first_headers)
        revoked = self.client.get("/api/v1/auth/me", headers=first_headers)

        self.assertEqual(first_login.status_code, 200)
        self.assertEqual(authenticated.status_code, 200)
        self.assertEqual(logout.status_code, 200)
        self.assertTrue(logout.json["revoked"])
        self.assertEqual(revoked.status_code, 401)
        self.assertEqual(revoked.json["error"]["code"], "invalid_token")

        second_login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin@example.com",
                "password": "a-long-test-password-123",
            },
        )
        second_headers = {
            "Authorization": f"Bearer {second_login.json['access_token']}"
        }
        self.assertEqual(second_login.status_code, 200)
        self.assertNotEqual(first_token, second_login.json["access_token"])

        recreated_app = create_app(
            repository=self.repository,
            auth_config=AuthConfig(
                "test-only-secret-key-with-at-least-32-bytes",
                3600,
            ),
        )
        recreated_app.config["TESTING"] = True
        recreated_client = recreated_app.test_client()

        old_after_recreate = recreated_client.get(
            "/api/v1/auth/me",
            headers=first_headers,
        )
        new_after_recreate = recreated_client.get(
            "/api/v1/auth/me",
            headers=second_headers,
        )

        self.assertEqual(old_after_recreate.status_code, 401)
        self.assertEqual(new_after_recreate.status_code, 200)
        self.assertEqual(new_after_recreate.json["user"]["role"], "admin")

    def test_expired_bearer_token_is_rejected(self):
        auth_manager = AuthManager(
            AuthConfig("test-expiration-secret-key-32-plus-bytes", 1)
        )
        user = self.repository.get_user_by_email("admin@example.com")
        token = auth_manager.issue_token(user)
        with patch.object(
            auth_manager._serializer,
            "loads",
            side_effect=SignatureExpired("Token has expired."),
        ):
            with self.assertRaises(ApiError) as raised:
                auth_manager.user_from_token(self.repository, token)

        self.assertEqual(raised.exception.status_code, 401)
        self.assertEqual(raised.exception.code, "invalid_token")

    def test_duplicate_user_creation_is_rejected(self):
        duplicate = self.client.post(
            "/api/v1/users",
            json={
                "email": "admin@example.com",
                "password": "another-valid-password-123",
            },
            headers=self.auth_headers,
        )

        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.json["error"]["code"], "user_exists")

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

    def test_analytics_summary_counts_are_not_limited_to_recent_result_limits(self):
        self.register_machine()
        with self.repository._lock:
            self.repository._readings["M001"] = [
                {
                    "reading_id": f"reading-{index}",
                    "machine_id": "M001",
                    "recorded_at": f"2026-01-01T00:{index % 60:02d}:00Z",
                }
                for index in range(501)
            ]
            self.repository._predictions["M001"] = [
                {
                    "prediction_id": f"prediction-{index}",
                    "risk_category": "CRITICAL",
                }
                for index in range(501)
            ]
            self.repository._anomalies["M001"] = [
                {"is_anomaly": index % 2 == 0}
                for index in range(501)
            ]
            self.repository._work_orders = {
                "work-order-pending": {
                    "status": "pending",
                    "created_at": "2026-01-01T00:00:00Z",
                },
                "work-order-progress": {
                    "status": "in_progress",
                    "created_at": "2026-01-01T00:01:00Z",
                },
                "work-order-completed": {
                    "status": "completed",
                    "created_at": "2026-01-01T00:02:00Z",
                },
            }

        response = self.client.get(
            "/api/v1/analytics/summary",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["registered_machines"], 1)
        self.assertEqual(response.json["sensor_readings"], 501)
        self.assertEqual(response.json["predictions"], 501)
        self.assertEqual(response.json["critical_predictions"], 501)
        self.assertEqual(response.json["anomalies"], 251)
        self.assertEqual(response.json["work_orders"], 3)
        self.assertEqual(response.json["active_work_orders"], 2)
        self.assertEqual(response.json["completed_work_orders"], 1)

    def test_analytics_summary_keeps_latest_reading_for_each_machine(self):
        self.register_machine("M001")
        self.register_machine("M002")
        with self.repository._lock:
            self.repository._readings["M001"] = [
                {
                    "reading_id": "M001-old",
                    "machine_id": "M001",
                    "recorded_at": "2026-01-01T00:00:00Z",
                },
                {
                    "reading_id": "M001-latest",
                    "machine_id": "M001",
                    "recorded_at": "2026-01-01T00:02:00Z",
                },
            ]
            self.repository._readings["M002"] = [
                {
                    "reading_id": "M002-latest",
                    "machine_id": "M002",
                    "recorded_at": "2026-01-01T00:01:00Z",
                },
            ]

        response = self.client.get(
            "/api/v1/analytics/summary",
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["reading_id"] for item in response.json["latest_readings"]],
            ["M001-latest", "M002-latest"],
        )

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

    def test_concurrent_readings_create_only_one_unresolved_work_order(self):
        self.register_machine()

        def submit_reading(_):
            return record_sensor_reading(
                self.repository,
                "M001",
                SAMPLE_READING,
                work_order_threshold=0.0,
            )

        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(submit_reading, range(12)))

        work_orders = self.repository.list_work_orders()
        predictions = self.repository.list_predictions()
        anomalies = self.repository.list_anomalies()
        readings = self.repository.list_readings("M001", 500)

        self.assertEqual(len(readings), 12)
        self.assertEqual(len(predictions), 12)
        self.assertEqual(len(anomalies), 12)
        self.assertEqual(len(work_orders), 1)
        self.assertEqual(
            sum(result["work_order"] is not None for result in results),
            1,
        )

    def test_completed_work_order_does_not_block_future_work_order(self):
        self.register_machine()

        first = record_sensor_reading(
            self.repository,
            "M001",
            SAMPLE_READING,
            work_order_threshold=0.0,
        )
        work_order_id = first["work_order"]["work_order_id"]
        self.repository.update_work_order(
            work_order_id,
            "in_progress",
            "2026-12-21T00:00:00.000Z",
        )
        self.repository.update_work_order(
            work_order_id,
            "completed",
            "2026-12-21T00:01:00.000Z",
        )

        second = record_sensor_reading(
            self.repository,
            "M001",
            SAMPLE_READING,
            work_order_threshold=0.0,
        )

        self.assertIsNotNone(first["work_order"])
        self.assertIsNotNone(second["work_order"])
        self.assertEqual(len(self.repository.list_work_orders()), 2)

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
        invalid_transition = client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "pending"},
            headers=self.auth_headers,
        )

        self.assertEqual(started.status_code, 200)
        self.assertEqual(started.json["status"], "in_progress")
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.json["status"], "completed")
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.json["error"]["code"], "invalid_status")
        self.assertEqual(invalid_transition.status_code, 400)
        self.assertEqual(invalid_transition.json["error"]["code"], "invalid_transition")

    def test_pending_cannot_skip_directly_to_completed(self):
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

        response = client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "completed"},
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["error"]["code"], "invalid_transition")
        self.assertIn("pending", response.json["error"]["message"])
        self.assertIn("completed", response.json["error"]["message"])

    def test_completed_work_order_cannot_be_reopened_or_reset(self):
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
        client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "in_progress"},
            headers=self.auth_headers,
        )
        client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "completed"},
            headers=self.auth_headers,
        )

        reopened = client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "in_progress"},
            headers=self.auth_headers,
        )
        reset = client.patch(
            f"/api/v1/work-orders/{work_order_id}",
            json={"status": "pending"},
            headers=self.auth_headers,
        )

        self.assertEqual(reopened.status_code, 400)
        self.assertEqual(reopened.json["error"]["code"], "invalid_transition")
        self.assertEqual(reset.status_code, 400)
        self.assertEqual(reset.json["error"]["code"], "invalid_transition")

    def test_missing_work_order_returns_not_found(self):
        response = self.client.patch(
            "/api/v1/work-orders/00000000-0000-0000-0000-000000000000",
            json={"status": "in_progress"},
            headers=self.auth_headers,
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json["error"]["code"], "work_order_not_found")

    def test_work_order_update_requires_authentication(self):
        response = self.client.patch(
            "/api/v1/work-orders/00000000-0000-0000-0000-000000000000",
            json={"status": "in_progress"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json["error"]["code"], "authentication_required")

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
