import unittest
from unittest.mock import patch

import mysql.connector

from backend.database.mysql_repository import MySQLRepository


class TransactionCursor:
    def __init__(self, *, unresolved=False, fail_insert=False):
        self.unresolved = unresolved
        self.fail_insert = fail_insert
        self.statements = []
        self.result = None
        self.closed = False

    def execute(self, sql, parameters=()):
        self.statements.append((sql, parameters))
        self.result = ("M001",) if sql.startswith("SELECT machine_id") else None
        if "SELECT work_order_id" in sql and self.unresolved:
            self.result = ("existing-work-order",)
        if "INSERT INTO maintenance_work_orders" in sql and self.fail_insert:
            raise mysql.connector.Error("simulated query failure")

    def fetchone(self):
        return self.result

    def close(self):
        self.closed = True


class TransactionConnection:
    def __init__(self, cursor):
        self._cursor = cursor
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def work_order():
    return {
        "work_order_id": "work-order-new",
        "machine_id": "M001",
        "prediction_id": "prediction-new",
        "failure_probability": 0.9,
        "risk_level": "CRITICAL",
        "problem_description": "Controlled test",
        "recommended_action": "Inspect",
        "status": "pending",
    }


class MySQLRepositoryAuditTests(unittest.TestCase):
    def make_repository(self, *, unresolved=False, fail_insert=False):
        cursor = TransactionCursor(
            unresolved=unresolved,
            fail_insert=fail_insert,
        )
        connection = TransactionConnection(cursor)
        repository = object.__new__(MySQLRepository)
        return repository, connection, cursor

    def test_work_order_creation_locks_machine_and_commits_atomically(self):
        repository, connection, cursor = self.make_repository()

        with patch.object(repository, "_get_connection", return_value=connection):
            inserted = repository.add_work_order(work_order())

        self.assertTrue(inserted)
        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)
        self.assertTrue(cursor.closed)
        self.assertTrue(connection.closed)
        statements = [sql for sql, _ in cursor.statements]
        self.assertIn(
            "SELECT machine_id FROM machines WHERE machine_id = %s FOR UPDATE",
            statements,
        )
        self.assertTrue(
            next(
                index
                for index, sql in enumerate(statements)
                if "SELECT work_order_id" in sql
            )
            < next(
                index
                for index, sql in enumerate(statements)
                if "INSERT INTO maintenance_work_orders" in sql
            )
        )

    def test_unresolved_work_order_prevents_insert_and_rolls_back(self):
        repository, connection, cursor = self.make_repository(unresolved=True)

        with patch.object(repository, "_get_connection", return_value=connection):
            inserted = repository.add_work_order(work_order())

        self.assertFalse(inserted)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.rolled_back)
        self.assertFalse(
            any("INSERT INTO maintenance_work_orders" in sql for sql, _ in cursor.statements)
        )
        self.assertTrue(cursor.closed)
        self.assertTrue(connection.closed)

    def test_failed_work_order_insert_rolls_back_and_propagates(self):
        repository, connection, cursor = self.make_repository(fail_insert=True)

        with patch.object(repository, "_get_connection", return_value=connection):
            with self.assertRaisesRegex(mysql.connector.Error, "simulated query failure"):
                repository.add_work_order(work_order())

        self.assertFalse(connection.committed)
        self.assertTrue(connection.rolled_back)
        self.assertTrue(cursor.closed)
        self.assertTrue(connection.closed)


if __name__ == "__main__":
    unittest.main()
