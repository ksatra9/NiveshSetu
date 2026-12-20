"""Repository helpers for Feature 6 — Parallel Financial Lives Simulator."""

from typing import Any
from app.database.repositories import SimulationRepository


def list_user_parallel_simulations(user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
    return SimulationRepository().list_for_user(user_id, simulation_type="parallel_financial_lives", limit=limit)
