"""MySQL implementation of the machine, reading, and user repositories."""

import logging
import json
from decimal import Decimal
from typing import Any, Optional, Sequence
from uuid import uuid4

import mysql.connector
from mysql.connector.errors import IntegrityError
from mysql.connector.pooling import MySQLConnectionPool

from backend.config import DatabaseConfig


LOGGER = logging.getLogger(__name__)


def _serialize_row(row: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if row is None:
        return None
    result = {}
    for key, value in row.items():
        if hasattr(value, "isoformat"):
            result[key] = value.isoformat(timespec="milliseconds") + "Z"
        elif isinstance(value, Decimal):
            result[key] = float(value)
        else:
            result[key] = value
    return result


class MySQLRepository:
    def __init__(self, config: DatabaseConfig) -> None:
        self._pool = MySQLConnectionPool(
            pool_name="doontime_" + uuid4().hex[:12],
            pool_size=config.pool_size,
            pool_reset_session=True,
            host=config.host,
            port=config.port,
            user=config.user,
            password=config.password,
            database=config.database,
            charset="utf8mb4",
            collation="utf8mb4_0900_ai_ci",
            connection_timeout=5,
            autocommit=False,
        )

    def _get_connection(self):
        connection = self._pool.get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute("SET time_zone = '+00:00'")
        except mysql.connector.Error:
            cursor.close()
            connection.close()
            raise
        cursor.close()
        return connection

    @property
    def storage_name(self) -> str:
        return "MySQL"

    def ping(self) -> bool:
        connection = None
        try:
            connection = self._get_connection()
            connection.ping(reconnect=False, attempts=1, delay=0)
            return True
        except mysql.connector.Error:
            LOGGER.exception("MySQL health probe failed.")
            return False
        finally:
            if connection is not None:
                connection.close()

    def analytics_counts(self) -> dict[str, int]:
        return self._query(
            """
            SELECT
              (SELECT COUNT(*) FROM machines) AS registered_machines,
              (SELECT COUNT(*) FROM sensor_readings) AS sensor_readings,
              (SELECT COUNT(*) FROM predictions) AS predictions,
              (SELECT COUNT(*) FROM predictions
                WHERE risk_category = 'CRITICAL') AS critical_predictions,
              (SELECT COUNT(*) FROM anomalies
                WHERE is_anomaly = TRUE) AS anomalies,
              (SELECT COUNT(*) FROM maintenance_work_orders) AS work_orders,
              (SELECT COUNT(*) FROM maintenance_work_orders
                WHERE status != 'completed') AS active_work_orders,
              (SELECT COUNT(*) FROM maintenance_work_orders
                WHERE status = 'completed') AS completed_work_orders
            """,
            fetch_one=True,
        )

    def _query(
        self,
        sql: str,
        parameters: Sequence[Any] = (),
        fetch_one: bool = False,
    ) -> Any:
        connection = self._get_connection()
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute(sql, parameters)
            if fetch_one:
                row = cursor.fetchone()
                return _serialize_row(row)
            return [_serialize_row(row) for row in cursor.fetchall()]
        finally:
            cursor.close()
            connection.close()

    def _insert(self, sql: str, parameters: Sequence[Any] = ()) -> bool:
        connection = self._get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute(sql, parameters)
            connection.commit()
            return True
        except IntegrityError as error:
            connection.rollback()
            if error.errno == 1062:
                return False
            raise
        except mysql.connector.Error:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def _write(self, sql: str, parameters: Sequence[Any] = ()) -> None:
        connection = self._get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute(sql, parameters)
            connection.commit()
        except mysql.connector.Error:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def list_machines(self) -> list[dict[str, Any]]:
        return self._query(
            "SELECT machine_id, name, created_at FROM machines ORDER BY machine_id"
        )

    def get_machine(self, machine_id: str) -> Optional[dict[str, Any]]:
        return self._query(
            "SELECT machine_id, name, created_at FROM machines WHERE machine_id = %s",
            (machine_id,),
            fetch_one=True,
        )

    def add_machine(self, machine: dict[str, Any]) -> bool:
        return self._insert(
            "INSERT INTO machines (machine_id, name) VALUES (%s, %s)",
            (machine["machine_id"], machine["name"]),
        )

    def add_reading(self, machine_id: str, reading: dict[str, Any]) -> None:
        self._write(
            """
            INSERT INTO sensor_readings (
              reading_id, machine_id, product_type, air_temperature_k,
              process_temperature_k, rotational_speed_rpm, torque_nm,
              tool_wear_min, data_source
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                reading["reading_id"],
                machine_id,
                reading["type"],
                reading["air_temperature_k"],
                reading["process_temperature_k"],
                reading["rotational_speed_rpm"],
                reading["torque_nm"],
                reading["tool_wear_min"],
                reading["data_source"],
            ),
        )

    def list_readings(
        self,
        machine_id: str,
        limit: int,
    ) -> Optional[list[dict[str, Any]]]:
        if self.get_machine(machine_id) is None:
            return None
        return self._query(
            """
            SELECT reading_id, machine_id, recorded_at, data_source,
                   product_type AS `type`, air_temperature_k,
                   process_temperature_k, rotational_speed_rpm, torque_nm,
                   tool_wear_min
            FROM sensor_readings
            WHERE machine_id = %s
            ORDER BY recorded_at DESC, reading_id DESC
            LIMIT %s
            """,
            (machine_id, limit),
        )

    def add_prediction(self, prediction: dict[str, Any]) -> None:
        self._write(
            """
            INSERT INTO predictions (
              prediction_id, reading_id, model_version, risk_score, risk_category
            ) VALUES (%s, %s, %s, %s, %s)
            """,
            (
                prediction["prediction_id"],
                prediction["reading_id"],
                prediction["model_version"],
                prediction["risk_score"],
                prediction["risk_category"],
            ),
        )

    def add_anomaly(self, anomaly: dict[str, Any]) -> None:
        self._write(
            """
            INSERT INTO anomalies (
              anomaly_id, reading_id, anomaly_score, is_anomaly, severity,
              range_flags, recommended_action
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                anomaly["anomaly_id"],
                anomaly["reading_id"],
                anomaly["anomaly_score"],
                anomaly["is_anomaly"],
                anomaly["severity"],
                json.dumps(anomaly["range_flags"]),
                anomaly["recommended_action"],
            ),
        )

    def record_analysis_transaction(
        self,
        machine_id: str,
        reading: dict[str, Any],
        prediction: dict[str, Any],
        anomaly: dict[str, Any],
        work_order: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        connection = self._get_connection()
        cursor = connection.cursor()
        persisted_work_order = None
        try:
            cursor.execute(
                "SELECT machine_id FROM machines WHERE machine_id = %s FOR UPDATE",
                (machine_id,),
            )
            if cursor.fetchone() is None:
                raise KeyError(machine_id)

            cursor.execute(
                """
                INSERT INTO sensor_readings (
                  reading_id, machine_id, product_type, air_temperature_k,
                  process_temperature_k, rotational_speed_rpm, torque_nm,
                  tool_wear_min, data_source
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    reading["reading_id"],
                    machine_id,
                    reading["type"],
                    reading["air_temperature_k"],
                    reading["process_temperature_k"],
                    reading["rotational_speed_rpm"],
                    reading["torque_nm"],
                    reading["tool_wear_min"],
                    reading["data_source"],
                ),
            )
            cursor.execute(
                """
                INSERT INTO predictions (
                  prediction_id, reading_id, model_version, risk_score, risk_category
                ) VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    prediction["prediction_id"],
                    prediction["reading_id"],
                    prediction["model_version"],
                    prediction["risk_score"],
                    prediction["risk_category"],
                ),
            )
            cursor.execute(
                """
                INSERT INTO anomalies (
                  anomaly_id, reading_id, anomaly_score, is_anomaly, severity,
                  range_flags, recommended_action
                ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    anomaly["anomaly_id"],
                    anomaly["reading_id"],
                    anomaly["anomaly_score"],
                    anomaly["is_anomaly"],
                    anomaly["severity"],
                    json.dumps(anomaly["range_flags"]),
                    anomaly["recommended_action"],
                ),
            )

            if work_order is not None:
                cursor.execute(
                    """
                    SELECT work_order_id
                    FROM maintenance_work_orders
                    WHERE machine_id = %s AND status != 'completed'
                    LIMIT 1
                    FOR UPDATE
                    """,
                    (machine_id,),
                )
                unresolved = cursor.fetchone()
                if unresolved is None:
                    cursor.execute(
                        """
                        INSERT INTO maintenance_work_orders (
                          work_order_id, machine_id, prediction_id, failure_probability,
                          risk_level, problem_description, recommended_action, status
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            work_order["work_order_id"],
                            work_order["machine_id"],
                            work_order["prediction_id"],
                            work_order["failure_probability"],
                            work_order["risk_level"],
                            work_order["problem_description"],
                            work_order["recommended_action"],
                            work_order["status"],
                        ),
                    )
                    persisted_work_order = work_order.copy()

            connection.commit()
            return persisted_work_order
        except mysql.connector.Error:
            connection.rollback()
            raise
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def add_work_order(self, work_order: dict[str, Any]) -> bool:
        connection = self._get_connection()
        cursor = connection.cursor()
        try:
            cursor.execute(
                "SELECT machine_id FROM machines WHERE machine_id = %s FOR UPDATE",
                (work_order["machine_id"],),
            )
            cursor.fetchone()
            cursor.execute(
                """
                SELECT work_order_id
                FROM maintenance_work_orders
                WHERE machine_id = %s AND status != 'completed'
                LIMIT 1
                FOR UPDATE
                """,
                (work_order["machine_id"],),
            )
            if cursor.fetchone() is not None:
                connection.rollback()
                return False

            cursor.execute(
                """
                INSERT INTO maintenance_work_orders (
                  work_order_id, machine_id, prediction_id, failure_probability,
                  risk_level, problem_description, recommended_action, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    work_order["work_order_id"],
                    work_order["machine_id"],
                    work_order["prediction_id"],
                    work_order["failure_probability"],
                    work_order["risk_level"],
                    work_order["problem_description"],
                    work_order["recommended_action"],
                    work_order["status"],
                ),
            )
            connection.commit()
            return True
        except IntegrityError as error:
            connection.rollback()
            if error.errno == 1062:
                return False
            raise
        except mysql.connector.Error:
            connection.rollback()
            raise
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def list_work_orders(
        self,
        machine_id: str | None = None,
    ) -> list[dict[str, Any]] | None:
        if machine_id is not None and self.get_machine(machine_id) is None:
            return None
        where = " WHERE machine_id = %s" if machine_id is not None else ""
        parameters: tuple[Any, ...] = (machine_id,) if machine_id is not None else ()
        return self._query(
            f"""
            SELECT work_order_id, machine_id, prediction_id,
                   failure_probability, risk_level, problem_description,
                   recommended_action, status, created_at, updated_at
            FROM maintenance_work_orders
            {where}
            ORDER BY created_at DESC, work_order_id DESC
            """,
            parameters,
        )

    def get_work_order(
        self,
        work_order_id: str,
    ) -> dict[str, Any] | None:
        return self._query(
            """
            SELECT work_order_id, machine_id, prediction_id,
                   failure_probability, risk_level, problem_description,
                   recommended_action, status, created_at, updated_at
            FROM maintenance_work_orders
            WHERE work_order_id = %s
            """,
            (work_order_id,),
            fetch_one=True,
        )

    def update_work_order(
        self,
        work_order_id: str,
        status: str,
        updated_at: str,
    ) -> dict[str, Any] | None:
        existing = self._query(
            """
            SELECT work_order_id, status
            FROM maintenance_work_orders
            WHERE work_order_id = %s
            """,
            (work_order_id,),
            fetch_one=True,
        )
        if existing is None:
            return None
        current_status = existing["status"]
        allowed = (
            (current_status == "pending" and status == "in_progress")
            or (current_status == "in_progress" and status == "completed")
        )
        if not allowed:
            return None
        self._write(
            "UPDATE maintenance_work_orders SET status = %s WHERE work_order_id = %s",
            (status, work_order_id),
        )
        return self._query(
            """
            SELECT work_order_id, machine_id, prediction_id,
                   failure_probability, risk_level, problem_description,
                   recommended_action, status, created_at, updated_at
            FROM maintenance_work_orders
            WHERE work_order_id = %s
            """,
            (work_order_id,),
            fetch_one=True,
        )

    def list_predictions(
        self,
        machine_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]] | None:
        if machine_id is not None and self.get_machine(machine_id) is None:
            return None
        join = " JOIN sensor_readings sr ON sr.reading_id = p.reading_id"
        where = " WHERE sr.machine_id = %s" if machine_id is not None else ""
        parameters: tuple[Any, ...] = (machine_id, limit) if machine_id is not None else (limit,)
        return self._query(
            f"""
            SELECT p.prediction_id, p.reading_id, sr.machine_id, p.model_version,
                   p.risk_score, p.risk_category, p.created_at
            FROM predictions p{join}{where}
            ORDER BY p.created_at DESC, p.prediction_id DESC
            LIMIT %s
            """,
            parameters,
        )

    def list_anomalies(
        self,
        machine_id: str | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        if machine_id is not None and self.get_machine(machine_id) is None:
            return None
        join = " JOIN sensor_readings sr ON sr.reading_id = a.reading_id"
        where = " WHERE sr.machine_id = %s" if machine_id is not None else ""
        parameters: tuple[Any, ...] = (machine_id, limit) if machine_id is not None else (limit,)
        rows = self._query(
            f"""
            SELECT a.anomaly_id, a.reading_id, sr.machine_id, a.anomaly_score, a.is_anomaly,
                   a.severity, a.range_flags, a.recommended_action, a.detected_at
            FROM anomalies a{join}{where}
            ORDER BY a.detected_at DESC, a.anomaly_id DESC
            LIMIT %s
            """,
            parameters,
        )
        for row in rows:
            if isinstance(row.get("range_flags"), str):
                import json
                row["range_flags"] = json.loads(row["range_flags"])
        return rows

    def add_user(self, user: dict[str, Any]) -> bool:
        return self._insert(
            """
            INSERT INTO users (user_id, email, password_hash, role, is_active)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                user["user_id"],
                user["email"],
                user["password_hash"],
                user["role"],
                user.get("is_active", True),
            ),
        )

    def get_user_by_email(self, email: str) -> Optional[dict[str, Any]]:
        return self._query(
            """
            SELECT user_id, email, password_hash, role, is_active
            FROM users WHERE email = %s
            """,
            (email.lower(),),
            fetch_one=True,
        )

    def get_user_by_id(self, user_id: str) -> Optional[dict[str, Any]]:
        return self._query(
            """
            SELECT user_id, email, password_hash, role, is_active
            FROM users WHERE user_id = %s
            """,
            (user_id,),
            fetch_one=True,
        )

    def count_users(self) -> int:
        row = self._query("SELECT COUNT(*) AS user_count FROM users", fetch_one=True)
        return int(row["user_count"])

    def revoke_token(self, token_id: str, user_id: str, expires_at: str) -> None:
        self._write(
            """
            INSERT INTO revoked_tokens (token_id, user_id, expires_at)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE revoked_at = revoked_at
            """,
            (token_id, user_id, expires_at),
        )

    def is_token_revoked(self, token_id: str) -> bool:
        row = self._query(
            "SELECT 1 AS revoked FROM revoked_tokens WHERE token_id = %s",
            (token_id,),
            fetch_one=True,
        )
        return row is not None
