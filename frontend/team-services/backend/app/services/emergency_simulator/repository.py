"""Repository helpers for Feature 4 — Financial Emergency Simulator."""

from typing import Any
from app.database.repositories import FinancialProfileRepository, SimulationRepository


def get_user_financial_profile(user_id: str) -> dict[str, Any] | None:
    return FinancialProfileRepository().get_by_user(user_id)


def list_user_emergency_simulations(user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
    return SimulationRepository().list_for_user(user_id, simulation_type="financial_emergency", limit=limit)
