import unittest
from unittest.mock import patch

from mysql.connector.errors import Error as MySQLError

from backend.config import AuthConfig, DatabaseConfig, MaintenanceConfig


class ConfigurationTests(unittest.TestCase):
    def test_database_config_requires_credentials_without_showing_values(self):
        with self.assertRaisesRegex(RuntimeError, "DOONTIME_DB_USER"):
            DatabaseConfig.from_env({})

    def test_database_config_parses_defaults_and_rejects_bad_port(self):
        config = DatabaseConfig.from_env(
            {
                "DOONTIME_DB_USER": "doontime_app",
                "DOONTIME_DB_PASSWORD": "test-password",
            }
        )
        self.assertEqual(config.host, "127.0.0.1")
        self.assertEqual(config.database, "doontime")

        with self.assertRaisesRegex(RuntimeError, "DOONTIME_DB_PORT"):
            DatabaseConfig.from_env(
                {
                    "DOONTIME_DB_USER": "doontime_app",
                    "DOONTIME_DB_PASSWORD": "test-password",
                    "DOONTIME_DB_PORT": "70000",
                }
            )

    def test_auth_config_requires_a_strong_secret(self):
        with self.assertRaisesRegex(RuntimeError, "32 bytes"):
            AuthConfig.from_env({"DOONTIME_AUTH_SECRET": "short"})
        config = AuthConfig.from_env(
            {"DOONTIME_AUTH_SECRET": "test-only-secret-that-is-at-least-32-bytes"}
        )
        self.assertEqual(config.token_ttl_seconds, 3600)

    def test_maintenance_threshold_is_configurable_and_bounded(self):
        config = MaintenanceConfig.from_env(
            {"DOONTIME_WORK_ORDER_THRESHOLD": "0.65"}
        )
        self.assertEqual(config.work_order_threshold, 0.65)
        with self.assertRaisesRegex(RuntimeError, "between 0 and 1"):
            MaintenanceConfig.from_env(
                {"DOONTIME_WORK_ORDER_THRESHOLD": "1.5"}
            )

    def test_admin_bootstrap_masks_mysql_1045_error(self):
        from backend.create_admin import main

        error = MySQLError("access denied with credentials")
        error.errno = 1045
        environment = {
            "DOONTIME_DB_USER": "doontime_app",
            "DOONTIME_DB_PASSWORD": "test-password",
            "DOONTIME_AUTH_SECRET": "test-only-secret-that-is-at-least-32-bytes",
        }
        with patch.dict("os.environ", environment, clear=True):
            with patch(
                "backend.create_admin.MySQLRepository",
                side_effect=error,
            ):
                with self.assertRaisesRegex(
                    RuntimeError,
                    "MySQL authentication failed \\(error 1045\\)",
                ) as raised:
                    main()
        self.assertNotIn("test-password", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
