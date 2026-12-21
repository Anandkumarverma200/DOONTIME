"""Validated machine registry and sensor-reading operations."""

from datetime import datetime, timezone
import math
import re
from typing import Any
from uuid import uuid4

from backend.services.errors import ApiError
from backend.services.ml_service import analyze_reading
from backend.services.maintenance_service import generate_work_order

SENSOR_FIELDS = (
    "air_temperature_k",
    "process_temperature_k",
    "rotational_speed_rpm",
    "torque_nm",
    "tool_wear_min",
)
MACHINE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MACHINE_FIELDS = {"machine_id", "name"}
READING_FIELDS = {"type", *SENSOR_FIELDS, "data_source"}
PRODUCT_TYPES = {"L", "M", "H"}
DATA_SOURCES = {"simulated", "sensor"}

def _reject_unknown_fields(payload: dict[str, Any], allowed: set[str]) -> None:
    unexpected = sorted(set(payload) - allowed)
    if unexpected:
        raise ApiError(
            400,
            "unexpected_fields",
            f"Unexpected fields: {', '.join(unexpected)}.",
        )


def _required_text(payload: dict[str, Any], field: str, max_length: int) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "invalid_field", f"{field} must be a non-empty string.")
    cleaned = value.strip()
    if len(cleaned) > max_length:
        raise ApiError(
            400,
            "invalid_field",
            f"{field} must not exceed {max_length} characters.",
        )
    return cleaned


def _timestamp_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


def create_machine(repository, payload: dict[str, Any]) -> dict[str, Any]:
    _reject_unknown_fields(payload, MACHINE_FIELDS)
    machine_id = _required_text(payload, "machine_id", 64)
    if not MACHINE_ID_PATTERN.fullmatch(machine_id):
        raise ApiError(
            400,
            "invalid_machine_id",
            "machine_id must start with a letter or digit and contain only "
            "letters, digits, '.', '_' or '-'.",
        )
    name = _required_text(payload, "name", 120)
    machine = {
        "machine_id": machine_id,
        "name": name,
        "created_at": _timestamp_now(),
    }
    if not repository.add_machine(machine):
        raise ApiError(409, "machine_exists", "A machine with this ID already exists.")
    return machine


def list_machines(repository) -> list[dict[str, Any]]:
    return repository.list_machines()


def get_machine(repository, machine_id: str) -> dict[str, Any]:
    machine = repository.get_machine(machine_id)
    if machine is None:
        raise ApiError(404, "machine_not_found", "Machine was not found.")
    return machine


def record_sensor_reading(
    repository,
    machine_id: str,
    payload: dict[str, Any],
    work_order_threshold: float = 0.80,
) -> dict[str, Any]:
    _reject_unknown_fields(payload, READING_FIELDS)
    get_machine(repository, machine_id)

    product_type = _required_text(payload, "type", 1).upper()
    if product_type not in PRODUCT_TYPES:
        raise ApiError(
            400,
            "invalid_type",
            "type must be one of the dataset product variants L, M, or H.",
        )
    data_source = _required_text(payload, "data_source", 16).lower()
    if data_source not in DATA_SOURCES:
        raise ApiError(
            400,
            "invalid_data_source",
            "data_source must be 'simulated' or 'sensor'.",
        )

    sensor_values = {}
    for field in SENSOR_FIELDS:
        value = payload.get(field)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ApiError(400, "invalid_sensor_value", f"{field} must be numeric.")
        numeric_value = float(value)
        if not math.isfinite(numeric_value):
            raise ApiError(400, "invalid_sensor_value", f"{field} must be finite.")
        sensor_values[field] = numeric_value

    reading = {
        "reading_id": str(uuid4()),
        "machine_id": machine_id,
        "recorded_at": _timestamp_now(),
        "data_source": data_source,
        "type": product_type,
        **sensor_values,
    }
    analysis = analyze_reading(reading)
    prediction = {
        "prediction_id": str(uuid4()),
        "reading_id": reading["reading_id"],
        "created_at": reading["recorded_at"],
        **analysis["prediction"],
    }
    anomaly = {
        "anomaly_id": str(uuid4()),
        "reading_id": reading["reading_id"],
        "detected_at": reading["recorded_at"],
        **analysis["anomaly"],
    }
    work_order = generate_work_order(
        repository,
        machine_id,
        prediction,
        work_order_threshold,
    )
    work_order = repository.record_analysis_transaction(
        machine_id,
        reading,
        prediction,
        anomaly,
        work_order,
    )
    return {
        **reading,
        "prediction": prediction,
        "anomaly": anomaly,
        "work_order": work_order,
    }


def list_readings(repository, machine_id: str, limit: int) -> list[dict[str, Any]]:
    readings = repository.list_readings(machine_id, limit)
    if readings is None:
        raise ApiError(404, "machine_not_found", "Machine was not found.")
    return readings
