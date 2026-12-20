"""Repository for Table 7: simulations (unified engine store)."""

from typing import Any
from app.database.repositories.base import BaseRepository


class SimulationRepository(BaseRepository):
    table_name = "simulations"

    def save(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._insert(
            {
                "user_id": user_id,
                "conversation_id": data.get("conversation_id"),
                "simulation_type": data["simulation_type"],
                "scenario_type": data.get("scenario_type"),
                "title": data["title"],
                "input_parameters": data.get("input_parameters", {}),
                "financial_profile_snapshot": data.get("financial_profile_snapshot", {}),
                "simulation_results": data.get("simulation_results", {}),
                "chart_data": data.get("chart_data"),
                "user_decision": data.get("user_decision"),
                "ai_explanation": data.get("ai_explanation"),
                "assumptions": data.get("assumptions", {}),
                "warnings": list(data.get("warnings", [])),
                "engine_version": data.get("engine_version", "1.0.0"),
                "status": data.get("status", "completed"),
                "is_hypothetical": True,
            },
            actor_id=user_id,
            is_service_role=True,
        )

    def list_for_user(
        self,
        user_id: str,
        *,
        simulation_type: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        filters: dict[str, Any] = {"user_id": user_id}
        if simulation_type:
            filters["simulation_type"] = simulation_type
        return self._select(filters=filters, order_by="created_at", desc=True, limit=limit)

    def get_owned(self, sim_id: str, user_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"id": sim_id, "user_id": user_id}, limit=1)
        return rows[0] if rows else None
