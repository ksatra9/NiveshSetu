"""Repository for Table 12: financial_goals."""

from typing import Any
from app.core.exceptions import ResourceNotFoundError
from app.database.repositories.base import BaseRepository


class GoalRepository(BaseRepository):
    table_name = "financial_goals"

    def create(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._insert({"user_id": user_id, **data}, actor_id=user_id, is_service_role=True)

    def list_for_user(self, user_id: str, *, status: str | None = None) -> list[dict[str, Any]]:
        filters: dict[str, Any] = {"user_id": user_id}
        if status:
            filters["status"] = status
        return self._select(filters=filters, order_by="target_date", desc=False, actor_id=user_id, is_service_role=True)

    def get_owned(self, goal_id: str, user_id: str) -> dict[str, Any]:
        rows = self._select(
            filters={"id": goal_id, "user_id": user_id},
            limit=1,
            actor_id=user_id,
            is_service_role=True,
        )
        if not rows:
            raise ResourceNotFoundError(f"Financial goal '{goal_id}' not found.")
        return rows[0]

    def update_owned(self, goal_id: str, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        clean = {k: v for k, v in patch.items() if k not in ("id", "user_id")}
        rows = self._update({"id": goal_id, "user_id": user_id}, clean, actor_id=user_id, is_service_role=True)
        if not rows:
            raise ResourceNotFoundError(f"Financial goal '{goal_id}' not found.")
        return rows[0]

    def delete_owned(self, goal_id: str, user_id: str) -> bool:
        self.get_owned(goal_id, user_id)
        return self._delete({"id": goal_id, "user_id": user_id}, actor_id=user_id, is_service_role=True) > 0
