"""Repository helpers for Feature 11 — Interactive Financial Assessment."""

from typing import Any
from app.database.repositories import AssessmentRepository


def list_user_assessment_sessions(user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
    return AssessmentRepository().list_sessions(user_id, limit=limit)
