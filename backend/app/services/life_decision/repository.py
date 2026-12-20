"""Repository helpers for Feature 7 — Life Decision Simulator."""

from typing import Any
from app.database.repositories import LifeSimulationRepository


def get_active_life_session(user_id: str) -> dict[str, Any] | None:
    return LifeSimulationRepository().get_active_session(user_id)
