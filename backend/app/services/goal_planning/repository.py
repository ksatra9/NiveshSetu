"""Repository helpers for Feature 9 — Financial Goal Planning."""

from typing import Any
from app.database.repositories import GoalRepository, SimulationRepository


def list_user_goals(user_id: str) -> list[dict[str, Any]]:
    return GoalRepository().list_for_user(user_id)


def list_user_goal_simulations(user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
    return SimulationRepository().list_for_user(user_id, simulation_type="goal_planning", limit=limit)
