"""Repository for Table 1: profiles."""

from typing import Any
from app.database.repositories.base import BaseRepository
from app.database.supabase_client import utcnow_iso


class ProfileRepository(BaseRepository):
    table_name = "profiles"

    def get_by_id(self, user_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"id": user_id}, limit=1, actor_id=user_id, is_service_role=True)
        return rows[0] if rows else None

    def upsert_profile(self, user_id: str, data: dict[str, Any], *, is_service_role: bool = True) -> dict[str, Any]:
        existing = self.get_by_id(user_id)
        if existing:
            updated = self._update({"id": user_id}, data, actor_id=user_id, is_service_role=is_service_role)
            return updated[0] if updated else existing
        payload = {"id": user_id, "preferred_language": "en", "investment_experience": "beginner", "is_demo_user": False, **data}
        return self._insert(payload, actor_id=user_id, is_service_role=True)

    def update_consent(self, user_id: str, consent: bool) -> dict[str, Any]:
        return self.upsert_profile(user_id, {"financial_data_consent": consent, "consent_updated_at": utcnow_iso()})

    def delete_user_data(self, user_id: str) -> None:
        if self.gateway.is_live:
            self.gateway.raw_client.rpc("delete_user_owned_data", {"p_user_id": user_id}).execute()
            return
        self.gateway.memory_store.delete_user_owned_data(user_id)
