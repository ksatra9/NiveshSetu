"""Repository for Table 17: conversations."""

from typing import Any
from app.core.exceptions import ResourceNotFoundError
from app.database.repositories.base import BaseRepository


class ConversationRepository(BaseRepository):
    table_name = "conversations"

    def create(
        self,
        user_id: str,
        *,
        title: str = "New Conversation",
        language: str = "en",
        active_feature: str | None = None,
        session_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._insert(
            {
                "user_id": user_id,
                "title": title,
                "language": language,
                "active_feature": active_feature,
                "context_summary": None,
                "session_context": session_context or {},
                "is_archived": False,
            },
            actor_id=user_id,
            is_service_role=True,
        )

    def get_owned(self, conversation_id: str, user_id: str) -> dict[str, Any]:
        rows = self._select(
            filters={"id": conversation_id, "user_id": user_id},
            limit=1,
            actor_id=user_id,
            is_service_role=True,
        )
        if not rows:
            raise ResourceNotFoundError(f"Conversation '{conversation_id}' not found.")
        return rows[0]

    def list_for_user(
        self,
        user_id: str,
        *,
        search: str | None = None,
        include_archived: bool = False,
        limit: int = 30,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        rows = self._select(filters={"user_id": user_id}, order_by="updated_at", desc=True, actor_id=user_id)
        if not include_archived:
            rows = [r for r in rows if not r.get("is_archived", False)]
        if search:
            q = search.lower().strip()
            rows = [r for r in rows if q in (r.get("title") or "").lower() or q in (r.get("context_summary") or "").lower()]
        return rows[offset : offset + limit]

    def update_owned(self, conversation_id: str, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        self.get_owned(conversation_id, user_id)
        clean = {k: v for k, v in patch.items() if k not in ("id", "user_id")}
        return self._update({"id": conversation_id, "user_id": user_id}, clean, actor_id=user_id)[0]

    def delete_owned(self, conversation_id: str, user_id: str) -> bool:
        self.get_owned(conversation_id, user_id)
        return self._delete({"id": conversation_id, "user_id": user_id}, actor_id=user_id) > 0
