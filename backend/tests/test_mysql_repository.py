import unittest
from datetime import datetime

from backend.config import DatabaseConfig
from backend.database.mysql_repository import MySQLRepository


class FakeCursor:
    def __init__(self, connection, dictionary=False):
        self.connection = connection
        self.dictionary = dictionary
        self.one = None
        self.rows = []

    def execute(self, sql, parameters=()):
        self.connection.statements.append((sql, parameters))
        self.one = None
        if "AS registered_machines" in sql:
            self.one = {
                "registered_machines": 2,
                "sensor_readings": 501,
                "predictions": 502,
                "critical_predictions": 12,
                "anomalies": 8,
                "work_orders": 7,
                "active_work_orders": 4,
                "completed_work_orders": 3,
            }
        elif sql.startswith("SELECT machine_id"):
            self.one = {
                "machine_id": "M001",
                "name": "Press 1",
                "created_at": datetime(2026, 1, 2, 3, 4, 5, 123000),
            }

    def fetchone(self):
        return self.one

    def fetchall(self):
        return self.rows

    def close(self):
        pass


class FakeConnection:
    def __init__(self):
        self.statements = []
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self, dictionary=False):
        return FakeCursor(self, dictionary=dictionary)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True

    def ping(self, reconnect=False, attempts=1, delay=0):
        return None


class FakePool:
    def __init__(self, connection):
        self.connection = connection

    def get_connection(self):
        return self.connection


class MySQLRepositoryTests(unittest.TestCase):
    def make_repository(self):
        connection = FakeConnection()
        repository = object.__new__(MySQLRepository)
        repository._pool = FakePool(connection)
        return repository, connection

    def test_reads_use_parameterized_queries_and_utc_timestamps(self):
        repository, connection = self.make_repository()

        machine = repository.get_machine("M001")

        self.assertEqual(machine["machine_id"], "M001")
        self.assertEqual(machine["created_at"], "2026-01-02T03:04:05.123Z")
        self.assertIn(("SET time_zone = '+00:00'", ()), connection.statements)
        self.assertIn(
            (
                "SELECT machine_id, name, created_at FROM machines WHERE machine_id = %s",
                ("M001",),
            ),
            connection.statements,
        )
        self.assertTrue(connection.closed)

    def test_machine_insert_commits_using_bound_parameters(self):
        repository, connection = self.make_repository()

        inserted = repository.add_machine({"machine_id": "M001", "name": "Press 1"})

        self.assertTrue(inserted)
        self.assertTrue(connection.committed)
        self.assertIn(
            (
                "INSERT INTO machines (machine_id, name) VALUES (%s, %s)",
                ("M001", "Press 1"),
            ),
            connection.statements,
        )

    def test_analytics_counts_use_exact_database_aggregates(self):
        repository, connection = self.make_repository()

        counts = repository.analytics_counts()

        self.assertEqual(counts["registered_machines"], 2)
        self.assertEqual(counts["sensor_readings"], 501)
        self.assertEqual(counts["predictions"], 502)
        self.assertEqual(counts["critical_predictions"], 12)
        self.assertEqual(counts["active_work_orders"], 4)
        self.assertEqual(counts["completed_work_orders"], 3)
        query = connection.statements[-1][0]
        self.assertIn("COUNT(*) FROM sensor_readings", query)
        self.assertIn("COUNT(*) FROM predictions", query)
        self.assertIn("COUNT(*) FROM maintenance_work_orders", query)
        self.assertTrue(connection.closed)

    def test_mysql_settings_require_password_without_revealing_it(self):
        with self.assertRaisesRegex(RuntimeError, "DOONTIME_DB_PASSWORD"):
            DatabaseConfig.from_env({"DOONTIME_DB_USER": "doontime_app"})

    def test_atomic_analysis_transaction_locks_machine_and_commits(self):
        repository, connection = self.make_repository()
        reading = {
            "reading_id": "reading-1",
            "type": "L",
            "air_temperature_k": 300.0,
            "process_temperature_k": 310.0,
            "rotational_speed_rpm": 1500.0,
            "torque_nm": 40.0,
            "tool_wear_min": 100.0,
            "data_source": "simulated",
        }
        prediction = {
            "prediction_id": "prediction-1",
            "reading_id": "reading-1",
            "model_version": "test-model",
            "risk_score": 0.9,
            "risk_category": "CRITICAL",
        }
        anomaly = {
            "anomaly_id": "anomaly-1",
            "reading_id": "reading-1",
            "anomaly_score": -0.1,
            "is_anomaly": True,
            "severity": "HIGH",
            "range_flags": ["Tool wear [min]"],
            "recommended_action": "Inspect the machine.",
        }
        work_order = {
            "work_order_id": "work-order-1",
            "machine_id": "M001",
            "prediction_id": "prediction-1",
            "failure_probability": 0.9,
            "risk_level": "CRITICAL",
            "problem_description": "Test",
            "recommended_action": "Inspect",
            "status": "pending",
        }

        persisted = repository.record_analysis_transaction(
            "M001",
            reading,
            prediction,
            anomaly,
            work_order,
        )

        self.assertIsNotNone(persisted)
        self.assertTrue(connection.committed)
        sql = [statement[0] for statement in connection.statements]
        self.assertIn(
            "SELECT machine_id FROM machines WHERE machine_id = %s FOR UPDATE",
            sql,
        )
        self.assertEqual(
            sum("INSERT INTO sensor_readings" in statement for statement in sql),
            1,
        )
        self.assertEqual(
            sum("INSERT INTO predictions" in statement for statement in sql),
            1,
        )
        self.assertEqual(
            sum("INSERT INTO anomalies" in statement for statement in sql),
            1,
        )


if __name__ == "__main__":
    unittest.main()
