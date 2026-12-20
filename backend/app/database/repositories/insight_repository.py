"""Repository for Table 13: financial_insights."""

from typing import Any
from app.database.repositories.base import BaseRepository


class InsightRepository(BaseRepository):
    table_name = "financial_insights"

    def save(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._insert({"user_id": user_id, "is_read": False, **data}, actor_id=user_id, is_service_role=True)

    def list_for_user(self, user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
        return self._select(filters={"user_id": user_id}, order_by="created_at", desc=True, limit=limit)

    def mark_read(self, insight_id: str, user_id: str) -> dict[str, Any] | None:
        rows = self._update({"id": insight_id, "user_id": user_id}, {"is_read": True}, actor_id=user_id, is_service_role=True)
        return rows[0] if rows else None
