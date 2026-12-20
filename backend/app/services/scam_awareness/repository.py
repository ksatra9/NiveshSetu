"""Repository helpers for Feature 8 — Investment Scam Awareness."""

from typing import Any
from app.database.repositories import ScamRepository


def list_user_scam_attempts(user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
    return ScamRepository().list_attempts_for_user(user_id, limit=limit)
