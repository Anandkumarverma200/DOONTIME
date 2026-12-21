"""Version 1 machine and sensor-reading routes."""

from flask import Blueprint, g, jsonify, request
from datetime import datetime, timezone
import random
import csv
import io
import json
import logging
from pathlib import Path
from werkzeug.exceptions import BadRequest, UnsupportedMediaType

from backend.services.auth_service import (
    AuthManager,
    create_user,
    require_admin,
    require_auth,
)
from backend.services.errors import ApiError
from backend.services.machine_service import (
    create_machine,
    get_machine,
    list_machines,
    list_readings,
    record_sensor_reading,
)
from backend.services.maintenance_service import list_work_orders, update_work_order
from ml_engine.preprocessing import DEFAULT_DATASET_PATH, load_dataset

LOGGER = logging.getLogger(__name__)


def _json_object() -> dict:
    if not request.is_json:
        raise UnsupportedMediaType("Content-Type must be application/json.")
    try:
        payload = request.get_json()
    except BadRequest as error:
        raise BadRequest("Request body must contain valid JSON.") from error
    if not isinstance(payload, dict):
        raise ApiError(400, "invalid_request", "Request body must be a JSON object.")
    return payload


def _parse_limit(raw_limit: str) -> int:
    try:
        limit = int(raw_limit)
    except ValueError as error:
        raise ApiError(400, "invalid_limit", "limit must be an integer.") from error
    if not 1 <= limit <= 500:
        raise ApiError(400, "invalid_limit", "limit must be between 1 and 500.")
    return limit


def create_v1_blueprint(
    repository,
    auth_manager: AuthManager,
    maintenance_config=None,
) -> Blueprint:
    blueprint = Blueprint("api_v1", __name__)
    authenticated = require_auth(auth_manager, repository)
    work_order_threshold = (
        maintenance_config.work_order_threshold
        if maintenance_config is not None
        else 0.80
    )

    def timestamp_now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        )

    def analytics_summary():
        machines = list_machines(repository)
        predictions = repository.list_predictions(limit=500)
        anomalies = repository.list_anomalies(limit=500)
        work_orders = list_work_orders(repository) or []
        machine_readings = []
        for machine in machines:
            readings = list_readings(repository, machine["machine_id"], 500)
            machine_readings.extend(readings)
        active_work_orders = sum(
            item["status"] != "completed" for item in work_orders
        )
        anomaly_count = sum(
            bool(item.get("is_anomaly")) for item in anomalies
        )
        critical_predictions = sum(
            item.get("risk_category") == "CRITICAL" for item in predictions
        )
        latest_readings = sorted(
            machine_readings,
            key=lambda item: item.get("recorded_at", ""),
            reverse=True,
        )[:20]
        return {
            "registered_machines": len(machines),
            "sensor_readings": len(machine_readings),
            "predictions": len(predictions),
            "critical_predictions": critical_predictions,
            "anomalies": anomaly_count,
            "work_orders": len(work_orders),
            "active_work_orders": active_work_orders,
            "completed_work_orders": sum(
                item["status"] == "completed" for item in work_orders
            ),
            "latest_readings": latest_readings,
        }

    @blueprint.get("/health")
    def health():
        database_ready = repository.ping()
        return (
            jsonify(
                {
                    "status": "ok" if database_ready else "unavailable",
                    "api_version": "v1",
                    "storage": repository.storage_name,
                    "database": "connected" if database_ready else "unavailable",
                    "ml_predictions": "integrated",
                    "maintenance_threshold": work_order_threshold,
                }
            ),
            200 if database_ready else 503,
        )

    @blueprint.post("/auth/login")
    def login():
        payload = _json_object()
        unexpected = sorted(set(payload) - {"email", "password"})
        if unexpected:
            raise ApiError(
                400,
                "unexpected_fields",
                f"Unexpected fields: {', '.join(unexpected)}.",
            )
        user, token = auth_manager.authenticate(
            repository,
            payload.get("email"),
            payload.get("password"),
        )
        return jsonify(
            {
                "access_token": token,
                "token_type": "Bearer",
                "expires_in": auth_manager.token_ttl_seconds,
                "user": user,
            }
        )

    @blueprint.get("/auth/me")
    @authenticated
    def current_user():
        return jsonify({"user": g.current_user})

    @blueprint.post("/users")
    @authenticated
    @require_admin
    def register_operator():
        payload = _json_object()
        unexpected = sorted(set(payload) - {"email", "password"})
        if unexpected:
            raise ApiError(
                400,
                "unexpected_fields",
                f"Unexpected fields: {', '.join(unexpected)}.",
            )
        user = create_user(
            repository,
            payload.get("email"),
            payload.get("password"),
            role="operator",
        )
        return jsonify({"user": user}), 201

    @blueprint.get("/machines")
    @authenticated
    def machines():
        return jsonify({"items": list_machines(repository)})

    @blueprint.post("/machines")
    @authenticated
    def register_machine():
        machine = create_machine(repository, _json_object())
        return jsonify(machine), 201

    @blueprint.get("/machines/<machine_id>")
    @authenticated
    def machine_detail(machine_id: str):
        return jsonify(get_machine(repository, machine_id))

    @blueprint.post("/machines/<machine_id>/readings")
    @authenticated
    def create_reading(machine_id: str):
        reading = record_sensor_reading(
            repository,
            machine_id,
            _json_object(),
            work_order_threshold,
        )
        return jsonify(reading), 201

    @blueprint.post("/machines/<machine_id>/simulate")
    @authenticated
    def simulate_reading(machine_id: str):
        get_machine(repository, machine_id)
        dataset = load_dataset(DEFAULT_DATASET_PATH)
        row = dataset.iloc[random.randrange(len(dataset))]
        payload = {
            "type": str(row["Type"]),
            "air_temperature_k": float(row["Air temperature [K]"]),
            "process_temperature_k": float(row["Process temperature [K]"]),
            "rotational_speed_rpm": float(row["Rotational speed [rpm]"]),
            "torque_nm": float(row["Torque [Nm]"]),
            "tool_wear_min": float(row["Tool wear [min]"]),
            "data_source": "simulated",
        }
        reading = record_sensor_reading(
            repository,
            machine_id,
            payload,
            work_order_threshold,
        )
        return jsonify(reading), 201

    @blueprint.get("/machines/<machine_id>/readings")
    @authenticated
    def readings(machine_id: str):
        raw_limit = request.args.get("limit", "100")
        try:
            limit = int(raw_limit)
        except ValueError as error:
            raise ApiError(400, "invalid_limit", "limit must be an integer.") from error
        if not 1 <= limit <= 500:
            raise ApiError(400, "invalid_limit", "limit must be between 1 and 500.")
        return jsonify(
            {
                "machine_id": machine_id,
                "items": list_readings(repository, machine_id, limit),
            }
        )

    @blueprint.get("/predictions")
    @authenticated
    def predictions():
        limit = _parse_limit(request.args.get("limit", "100"))
        items = repository.list_predictions(limit=limit)
        return jsonify({"items": items})

    @blueprint.get("/machines/<machine_id>/predictions")
    @authenticated
    def machine_predictions(machine_id: str):
        limit = _parse_limit(request.args.get("limit", "100"))
        items = repository.list_predictions(machine_id=machine_id, limit=limit)
        if items is None:
            raise ApiError(404, "machine_not_found", "Machine was not found.")
        return jsonify({"machine_id": machine_id, "items": items})

    @blueprint.get("/anomalies")
    @authenticated
    def anomalies():
        limit = _parse_limit(request.args.get("limit", "100"))
        items = repository.list_anomalies(limit=limit)
        return jsonify({"items": items})

    @blueprint.get("/machines/<machine_id>/anomalies")
    @authenticated
    def machine_anomalies(machine_id: str):
        limit = _parse_limit(request.args.get("limit", "100"))
        items = repository.list_anomalies(machine_id=machine_id, limit=limit)
        if items is None:
            raise ApiError(404, "machine_not_found", "Machine was not found.")
        return jsonify({"machine_id": machine_id, "items": items})

    @blueprint.get("/work-orders")
    @authenticated
    def work_orders():
        return jsonify({"items": list_work_orders(repository)})

    @blueprint.get("/machines/<machine_id>/work-orders")
    @authenticated
    def machine_work_orders(machine_id: str):
        items = list_work_orders(repository, machine_id)
        if items is None:
            raise ApiError(404, "machine_not_found", "Machine was not found.")
        return jsonify({"machine_id": machine_id, "items": items})

    @blueprint.patch("/work-orders/<work_order_id>")
    @authenticated
    def change_work_order(work_order_id: str):
        payload = _json_object()
        unexpected = sorted(set(payload) - {"status"})
        if unexpected:
            raise ApiError(
                400,
                "unexpected_fields",
                f"Unexpected fields: {', '.join(unexpected)}.",
            )
        work_order = update_work_order(
            repository,
            work_order_id,
            payload.get("status"),
            timestamp_now(),
        )
        LOGGER.info(
            "Work order updated work_order_id=%s status=%s",
            work_order_id,
            work_order["status"],
        )
        return jsonify(work_order)

    @blueprint.get("/analytics/summary")
    @authenticated
    def analytics_summary_route():
        return jsonify(analytics_summary())

    @blueprint.get("/analytics/model-metrics")
    @authenticated
    def model_metrics():
        project_root = Path(__file__).resolve().parents[2]
        result = {}
        for name, filename in (
            ("failure", "failure_model_metrics.json"),
            ("anomaly", "anomaly_metrics.json"),
        ):
            path = project_root / "reports" / filename
            if not path.is_file():
                return (
                    jsonify({
                        "error": {
                            "code": "metrics_not_found",
                            "message": f"Model metrics artifact was not found: {filename}",
                        }
                    }),
                    503,
                )
            result[name] = json.loads(path.read_text(encoding="utf-8"))
        return jsonify(result)

    @blueprint.get("/reports/maintenance.csv")
    @authenticated
    def maintenance_csv_report():
        work_orders = list_work_orders(repository) or []
        output = io.StringIO(newline="")
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "work_order_id",
                "machine_id",
                "prediction_id",
                "failure_probability",
                "risk_level",
                "problem_description",
                "recommended_action",
                "status",
                "created_at",
                "updated_at",
            ],
        )
        writer.writeheader()
        for work_order in work_orders:
            writer.writerow({
                field: work_order.get(field, "")
                for field in writer.fieldnames
            })
        return output.getvalue(), 200, {
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": 'attachment; filename="doontime-maintenance-report.csv"',
        }

    @blueprint.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        return jsonify(
            {"error": {"code": error.code, "message": error.message}}
        ), error.status_code

    return blueprint
