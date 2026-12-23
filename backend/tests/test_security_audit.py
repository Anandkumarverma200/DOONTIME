import unittest

from backend.config import MaintenanceConfig


class SecurityAuditTests(unittest.TestCase):
    def test_maintenance_threshold_rejects_non_finite_values(self):
        for value in ("nan", "inf", "-inf"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(RuntimeError, "between 0 and 1"):
                    MaintenanceConfig.from_env(
                        {"DOONTIME_WORK_ORDER_THRESHOLD": value}
                    )


if __name__ == "__main__":
    unittest.main()
