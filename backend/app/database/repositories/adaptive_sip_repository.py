"""Repository for Tables 25 & 26: adaptive_sip_plans and adaptive_sip_history."""

from typing import Any
from app.database.repositories.base import BaseRepository


class AdaptiveSIPRepository(BaseRepository):
    table_name = "adaptive_sip_plans"

    def create_plan(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._insert({"user_id": user_id, "status": "active", "is_virtual": True, **data}, actor_id=user_id, is_service_role=True)

    def get_active_plan(self, user_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"user_id": user_id, "status": "active"}, order_by="updated_at", desc=True, limit=1)
        return rows[0] if rows else None

    def record_history(self, user_id: str, plan_id: str, data: dict[str, Any]) -> dict[str, Any]:
        payload = {"user_id": user_id, "plan_id": plan_id, **data}
        if self.gateway.is_live:
            return self.gateway.raw_client.table("adaptive_sip_history").upsert(
                payload, on_conflict="plan_id,contribution_month"
            ).execute().data[0]
        store = self.gateway.memory_store
        existing = store.select(
            "adaptive_sip_history",
            filters={"plan_id": plan_id, "contribution_month": data["contribution_month"]},
            is_service_role=True,
        )
        if existing:
            return store.update("adaptive_sip_history", {"id": existing[0]["id"]}, data, is_service_role=True)[0]
        return store.insert("adaptive_sip_history", payload, actor_id=user_id, is_service_role=True)

    def list_history(self, user_id: str, *, limit: int = 24) -> list[dict[str, Any]]:
        if self.gateway.is_live:
            return list(
                self.gateway.raw_client.table("adaptive_sip_history")
                .select("*")
                .eq("user_id", user_id)
                .order("contribution_month", desc=True)
                .limit(limit)
                .execute()
                .data
                or []
            )
        return self.gateway.memory_store.select(
            "adaptive_sip_history",
            filters={"user_id": user_id},
            order_by="contribution_month",
            desc=True,
            limit=limit,
            is_service_role=True,
        )
