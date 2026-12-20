"""Repository for Table 21: financial_readiness_history."""

from typing import Any
from app.database.repositories.base import BaseRepository


class ReadinessRepository(BaseRepository):
    table_name = "financial_readiness_history"

    def save_snapshot(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._insert({"user_id": user_id, **data}, actor_id=user_id, is_service_role=True)

    def get_latest(self, user_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"user_id": user_id}, order_by="created_at", desc=True, limit=1)
        return rows[0] if rows else None

    def list_history(self, user_id: str, *, limit: int = 24) -> list[dict[str, Any]]:
        return self._select(filters={"user_id": user_id}, order_by="created_at", desc=True, limit=limit)
