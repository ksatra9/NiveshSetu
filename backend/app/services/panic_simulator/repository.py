"""Repository helpers for Feature 5 — Investment Panic Simulator."""

from typing import Any
from app.database.repositories import FearRepository, SimulationRepository


def list_user_panic_simulations(user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
    return SimulationRepository().list_for_user(user_id, simulation_type="investment_panic", limit=limit)


def list_user_fears(user_id: str, *, limit: int = 5) -> list[dict[str, Any]]:
    return FearRepository().list_for_user(user_id, limit=limit)
