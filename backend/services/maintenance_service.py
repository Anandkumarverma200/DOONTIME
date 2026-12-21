"""Automatic work-order creation and status management."""

import logging
from typing import Any
from uuid import uuid4

from backend.services.errors import ApiError

LOGGER = logging.getLogger(__name__)


VALID_WORK_ORDER_STATUSES = {"pending", "in_progress", "completed"}
VALID_WORK_ORDER_TRANSITIONS = {
    "pending": {"in_progress"},
    "in_progress": {"completed"},
    "completed": set(),
}


def recommend_action(risk_category: str) -> str:
    actions = {
        "CRITICAL": "Stop the affected machine and perform an immediate inspection.",
        "HIGH": "Schedule urgent inspection and verify the affected sensor readings.",
        "MEDIUM": "Create a planned inspection and monitor the next readings.",
        "LOW": "Continue routine monitoring and document the operating condition.",
    }
    return actions.get(risk_category, "Inspect the machine and review sensor readings.")


def generate_work_order(
    repository,
    machine_id: str,
    prediction: dict[str, Any],
    threshold: float,
) -> dict[str, Any] | None:
    score = float(prediction["risk_score"])
    if score < threshold:
        return None

    work_order = {
        "work_order_id": str(uuid4()),
        "machine_id": machine_id,
        "prediction_id": prediction["prediction_id"],
        "failure_probability": score,
        "risk_level": prediction["risk_category"],
        "problem_description": (
            f"Model-estimated failure risk is {score:.1%}; "
            "risk category is "
            f"{prediction['risk_category']}."
        ),
        "recommended_action": recommend_action(prediction["risk_category"]),
        "status": "pending",
        "created_at": prediction["created_at"],
        "updated_at": prediction["created_at"],
    }
    return work_order


def list_work_orders(repository, machine_id: str | None = None) -> list[dict[str, Any]] | None:
    return repository.list_work_orders(machine_id=machine_id)


def update_work_order(
    repository,
    work_order_id: str,
    status: str,
    updated_at: str,
) -> dict[str, Any]:
    if status not in VALID_WORK_ORDER_STATUSES:
        raise ApiError(
            400,
            "invalid_status",
            "status must be pending, in_progress, or completed.",
        )
    current = repository.get_work_order(work_order_id)
    if current is None:
        raise ApiError(404, "work_order_not_found", "Work order was not found.")
    current_status = current["status"]
    if status not in VALID_WORK_ORDER_TRANSITIONS.get(current_status, set()):
        raise ApiError(
            400,
            "invalid_transition",
            f"Work order status cannot change from {current_status} to {status}.",
        )
    work_order = repository.update_work_order(work_order_id, status, updated_at)
    if work_order is None:
        raise ApiError(404, "work_order_not_found", "Work order was not found.")
    return work_order
