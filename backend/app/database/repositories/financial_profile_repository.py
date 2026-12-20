"""Repository for Table 2: financial_profiles."""

from typing import Any
from app.database.repositories.base import BaseRepository


class FinancialProfileRepository(BaseRepository):
    table_name = "financial_profiles"

    def get_by_user(self, user_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"user_id": user_id}, limit=1, actor_id=user_id, is_service_role=True)
        return rows[0] if rows else None

    def upsert_for_user(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_by_user(user_id)
        clean = {k: v for k, v in data.items() if k not in ("id", "user_id")}
        if existing:
            updated = self._update({"user_id": user_id}, clean, actor_id=user_id, is_service_role=True)
            return updated[0]
        return self._insert({"user_id": user_id, **clean}, actor_id=user_id, is_service_role=True)
