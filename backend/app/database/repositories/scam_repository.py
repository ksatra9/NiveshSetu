"""Repository for Tables 10 & 11: scam_scenarios (backend-only) and scam_attempts."""

from typing import Any
from app.database.repositories.base import BaseRepository


class ScamRepository(BaseRepository):
    table_name = "scam_scenarios"

    def list_public_scenarios(self, actor_id: str) -> list[dict[str, Any]]:
        if self.gateway.is_live:
            return list(self.gateway.raw_client.table("scam_scenarios_public").select("*").execute().data or [])
        return self.gateway.memory_store.select_public_view("scam_scenarios_public", actor_id=actor_id)

    def get_scenario_with_key(self, scenario_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"id": scenario_id}, limit=1, is_service_role=True)
        return rows[0] if rows else None

    def record_attempt(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        payload = {"user_id": user_id, **data}
        if self.gateway.is_live:
            return self.gateway.raw_client.table("scam_attempts").insert(payload).execute().data[0]
        return self.gateway.memory_store.insert("scam_attempts", payload, actor_id=user_id, is_service_role=True)

    def list_attempts_for_user(self, user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
        if self.gateway.is_live:
            return list(
                self.gateway.raw_client.table("scam_attempts")
                .select("*")
                .eq("user_id", user_id)
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
                .data
                or []
            )
        return self.gateway.memory_store.select(
            "scam_attempts",
            filters={"user_id": user_id},
            order_by="created_at",
            desc=True,
            limit=limit,
            actor_id=user_id,
            is_service_role=True,
        )
