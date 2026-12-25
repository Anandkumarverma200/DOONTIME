"""Volatile development repository, replaceable by the MySQL adapter in Phase 6."""

from threading import RLock
from typing import Any


class InMemoryRepository:
    """Thread-safe process-local store; data is lost when the process exits."""

    def __init__(self) -> None:
        self._machines: dict[str, dict[str, Any]] = {}
        self._readings: dict[str, list[dict[str, Any]]] = {}
        self._predictions: dict[str, list[dict[str, Any]]] = {}
        self._anomalies: dict[str, list[dict[str, Any]]] = {}
        self._work_orders: dict[str, dict[str, Any]] = {}
        self._users_by_id: dict[str, dict[str, Any]] = {}
        self._user_ids_by_email: dict[str, str] = {}
        self._revoked_tokens: dict[str, dict[str, Any]] = {}
        self._lock = RLock()

    @property
    def storage_name(self) -> str:
        return "in-memory, non-persistent"

    def ping(self) -> bool:
        return True

    def analytics_counts(self) -> dict[str, int]:
        with self._lock:
            predictions = [
                prediction
                for items in self._predictions.values()
                for prediction in items
            ]
            anomalies = [
                anomaly
                for items in self._anomalies.values()
                for anomaly in items
            ]
            work_orders = list(self._work_orders.values())
            completed_work_orders = sum(
                item["status"] == "completed" for item in work_orders
            )
            return {
                "registered_machines": len(self._machines),
                "sensor_readings": sum(
                    len(items) for items in self._readings.values()
                ),
                "predictions": len(predictions),
                "critical_predictions": sum(
                    item.get("risk_category") == "CRITICAL" for item in predictions
                ),
                "anomalies": sum(
                    bool(item.get("is_anomaly")) for item in anomalies
                ),
                "work_orders": len(work_orders),
                "active_work_orders": len(work_orders) - completed_work_orders,
                "completed_work_orders": completed_work_orders,
            }

    def list_machines(self) -> list[dict[str, Any]]:
        with self._lock:
            return [machine.copy() for machine in self._machines.values()]

    def get_machine(self, machine_id: str) -> dict[str, Any] | None:
        with self._lock:
            machine = self._machines.get(machine_id)
            return machine.copy() if machine else None

    def add_machine(self, machine: dict[str, Any]) -> bool:
        with self._lock:
            if machine["machine_id"] in self._machines:
                return False
            self._machines[machine["machine_id"]] = machine.copy()
            self._readings[machine["machine_id"]] = []
            return True

    def add_reading(self, machine_id: str, reading: dict[str, Any]) -> None:
        with self._lock:
            if machine_id not in self._machines:
                raise KeyError(machine_id)
            self._readings[machine_id].append(reading.copy())

    def list_readings(self, machine_id: str, limit: int) -> list[dict[str, Any]] | None:
        with self._lock:
            if machine_id not in self._machines:
                return None
            return [reading.copy() for reading in self._readings[machine_id][-limit:]][::-1]

    def add_prediction(self, prediction: dict[str, Any]) -> None:
        with self._lock:
            reading_id = prediction["reading_id"]
            for machine_id, readings in self._readings.items():
                if any(reading["reading_id"] == reading_id for reading in readings):
                    self._predictions.setdefault(machine_id, []).append(prediction.copy())
                    return
            raise KeyError(reading_id)

    def add_anomaly(self, anomaly: dict[str, Any]) -> None:
        with self._lock:
            reading_id = anomaly["reading_id"]
            for machine_id, readings in self._readings.items():
                if any(reading["reading_id"] == reading_id for reading in readings):
                    self._anomalies.setdefault(machine_id, []).append(anomaly.copy())
                    return
            raise KeyError(reading_id)

    def record_analysis_transaction(
        self,
        machine_id: str,
        reading: dict[str, Any],
        prediction: dict[str, Any],
        anomaly: dict[str, Any],
        work_order: dict[str, Any] | None,
    ) -> dict[str, Any] | None:
        with self._lock:
            if machine_id not in self._machines:
                raise KeyError(machine_id)

            unresolved = any(
                item["machine_id"] == machine_id and item["status"] != "completed"
                for item in self._work_orders.values()
            )
            persisted_work_order = None
            if work_order is not None and not unresolved:
                persisted_work_order = work_order.copy()

            self._readings[machine_id].append(reading.copy())
            self._predictions.setdefault(machine_id, []).append(prediction.copy())
            self._anomalies.setdefault(machine_id, []).append(anomaly.copy())
            if persisted_work_order is not None:
                self._work_orders[persisted_work_order["work_order_id"]] = persisted_work_order
            return persisted_work_order

    def list_predictions(self, machine_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            if machine_id is not None:
                if machine_id not in self._machines:
                    return None
                items = self._predictions.get(machine_id, [])
            else:
                items = [item for values in self._predictions.values() for item in values]
            return [item.copy() for item in items[-limit:]][::-1]

    def list_anomalies(self, machine_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            if machine_id is not None:
                if machine_id not in self._machines:
                    return None
                items = self._anomalies.get(machine_id, [])
            else:
                items = [item for values in self._anomalies.values() for item in values]
            return [item.copy() for item in items[-limit:]][::-1]

    def add_work_order(self, work_order: dict[str, Any]) -> bool:
        with self._lock:
            for existing in self._work_orders.values():
                if existing["prediction_id"] == work_order["prediction_id"]:
                    return False
                if (
                    existing["machine_id"] == work_order["machine_id"]
                    and existing["status"] != "completed"
                ):
                    return False
            self._work_orders[work_order["work_order_id"]] = work_order.copy()
            return True

    def list_work_orders(self, machine_id: str | None = None) -> list[dict[str, Any]] | None:
        with self._lock:
            if machine_id is not None and machine_id not in self._machines:
                return None
            items = [
                work_order.copy()
                for work_order in self._work_orders.values()
                if machine_id is None or work_order["machine_id"] == machine_id
            ]
            return sorted(items, key=lambda item: item["created_at"], reverse=True)

    def get_work_order(self, work_order_id: str) -> dict[str, Any] | None:
        with self._lock:
            work_order = self._work_orders.get(work_order_id)
            return work_order.copy() if work_order else None

    def update_work_order(
        self,
        work_order_id: str,
        status: str,
        updated_at: str,
    ) -> dict[str, Any] | None:
        with self._lock:
            work_order = self._work_orders.get(work_order_id)
            if work_order is None:
                return None
            current_status = work_order["status"]
            allowed = (
                (current_status == "pending" and status == "in_progress")
                or (current_status == "in_progress" and status == "completed")
            )
            if not allowed:
                return None
            work_order["status"] = status
            work_order["updated_at"] = updated_at
            return work_order.copy()

    def add_user(self, user: dict[str, Any]) -> bool:
        with self._lock:
            email = user["email"].lower()
            if email in self._user_ids_by_email:
                return False
            self._users_by_id[user["user_id"]] = user.copy()
            self._user_ids_by_email[email] = user["user_id"]
            return True

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        with self._lock:
            user_id = self._user_ids_by_email.get(email.lower())
            user = self._users_by_id.get(user_id) if user_id else None
            return user.copy() if user else None

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        with self._lock:
            user = self._users_by_id.get(user_id)
            return user.copy() if user else None

    def count_users(self) -> int:
        with self._lock:
            return len(self._users_by_id)

    def revoke_token(self, token_id: str, user_id: str, expires_at: str) -> None:
        with self._lock:
            self._revoked_tokens[token_id] = {
                "token_id": token_id,
                "user_id": user_id,
                "expires_at": expires_at,
            }

    def is_token_revoked(self, token_id: str) -> bool:
        with self._lock:
            return token_id in self._revoked_tokens
