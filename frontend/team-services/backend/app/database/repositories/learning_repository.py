"""Repository for Tables 5 & 6: learning_paths and learning_progress."""

import uuid
from typing import Any
from app.database.repositories.base import BaseRepository
from app.database.repositories.education_repository import EducationRepository
from app.database.supabase_client import utcnow_iso

_CATALOG_NS = uuid.UUID("11111111-2222-3333-4444-555555555555")


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, TypeError):
        return False


class LearningRepository(BaseRepository):
    table_name = "learning_paths"

    def resolve_lesson_uuid(self, lesson_code_or_uuid: str) -> str:
        """Resolve a human-readable lesson code (e.g., LES_SAVINGS) to its UUID."""
        val = str(lesson_code_or_uuid).strip()
        if _is_uuid(val):
            return val
        edu_repo = EducationRepository(gateway=self.gateway)
        row = edu_repo.get_by_code(val)
        if row and row.get("id"):
            return str(row["id"])
        return str(uuid.uuid5(_CATALOG_NS, f"lesson:{val}"))

    def resolve_lesson_code(self, lesson_uuid_or_code: str) -> str:
        """Resolve a lesson UUID back to its lesson_code (e.g., LES_SAVINGS)."""
        val = str(lesson_uuid_or_code).strip()
        if not _is_uuid(val):
            return val
        edu_repo = EducationRepository(gateway=self.gateway)
        row = edu_repo.get_by_id(val)
        if row and row.get("lesson_code"):
            return str(row["lesson_code"])
        return val

    def create_path(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        raw_ordered = list(data.get("ordered_lesson_ids") or [])
        uuid_ordered = [self.resolve_lesson_uuid(lid) for lid in raw_ordered]
        raw_curr = data.get("current_lesson_id")
        uuid_curr = self.resolve_lesson_uuid(raw_curr) if raw_curr else (uuid_ordered[0] if uuid_ordered else None)
        now = utcnow_iso()

        return self._insert(
            {
                "user_id": user_id,
                "path_title": data["path_title"],
                "knowledge_level": data.get("knowledge_level", "beginner"),
                "ordered_lesson_ids": uuid_ordered,
                "current_lesson_id": uuid_curr,
                "learning_objectives": list(data.get("learning_objectives", [])),
                "status": data.get("status", "active"),
                "created_at": now,
                "updated_at": now,
            },
            actor_id=user_id,
            is_service_role=True,
        )

    def update_path(self, path_id: str, user_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        """Update an owned learning_paths row, resolving lesson codes to UUIDs."""
        clean = {k: v for k, v in patch.items() if k not in ("id", "user_id")}
        if "ordered_lesson_ids" in clean and clean["ordered_lesson_ids"] is not None:
            clean["ordered_lesson_ids"] = [self.resolve_lesson_uuid(lid) for lid in clean["ordered_lesson_ids"]]
        if "current_lesson_id" in clean and clean["current_lesson_id"] is not None:
            clean["current_lesson_id"] = self.resolve_lesson_uuid(clean["current_lesson_id"])
        clean["updated_at"] = utcnow_iso()
        updated = self._update(
            {"id": path_id, "user_id": user_id},
            clean,
            actor_id=user_id,
            is_service_role=True,
        )
        return updated[0] if updated else {}

    def get_active_path(self, user_id: str) -> dict[str, Any] | None:
        rows = self._select(
            filters={"user_id": user_id, "status": "active"},
            order_by="updated_at",
            desc=True,
            limit=1,
            actor_id=user_id,
            is_service_role=True,
        )
        return rows[0] if rows else None

    def list_paths(self, user_id: str, *, limit: int = 10) -> list[dict[str, Any]]:
        return self._select(
            filters={"user_id": user_id},
            order_by="updated_at",
            desc=True,
            limit=limit,
            actor_id=user_id,
            is_service_role=True,
        )

    def upsert_progress(
        self,
        *,
        user_id: str,
        learning_path_id: str,
        lesson_id: str,
        status: str,
        completion_percentage: int,
        assessment_score: float | None = None,
        knowledge_gaps: list[str] | None = None,
    ) -> dict[str, Any]:
        lesson_uuid = self.resolve_lesson_uuid(lesson_id)
        pct = max(0, min(100, int(completion_percentage)))
        score_val = None if assessment_score is None else round(max(0.0, min(100.0, float(assessment_score))), 2)
        now = utcnow_iso()

        if self.gateway.is_live:
            existing = (
                self.gateway.raw_client.table("learning_progress")
                .select("*")
                .eq("learning_path_id", learning_path_id)
                .eq("lesson_id", lesson_uuid)
                .execute()
                .data
            )
            if existing:
                row = existing[0]
                patch = {
                    "status": status,
                    "completion_percentage": pct,
                    "assessment_score": score_val if score_val is not None else row.get("assessment_score"),
                    "attempt_count": int(row.get("attempt_count") or 0) + 1,
                    "knowledge_gaps": list(knowledge_gaps or []),
                    "completed_at": now if status == "completed" else row.get("completed_at"),
                    "updated_at": now,
                }
                return (
                    self.gateway.raw_client.table("learning_progress")
                    .update(patch)
                    .eq("id", row["id"])
                    .execute()
                    .data[0]
                )
            return (
                self.gateway.raw_client.table("learning_progress")
                .insert({
                    "user_id": user_id,
                    "learning_path_id": learning_path_id,
                    "lesson_id": lesson_uuid,
                    "status": status,
                    "completion_percentage": pct,
                    "assessment_score": score_val,
                    "attempt_count": 1,
                    "knowledge_gaps": list(knowledge_gaps or []),
                    "started_at": now,
                    "completed_at": now if status == "completed" else None,
                    "updated_at": now,
                })
                .execute()
                .data[0]
            )

        store = self.gateway.memory_store
        rows = store.select(
            "learning_progress",
            filters={"learning_path_id": learning_path_id, "lesson_id": lesson_uuid},
            actor_id=user_id,
            is_service_role=True,
        )
        if rows:
            ex = rows[0]
            patch = {
                "status": status,
                "completion_percentage": pct,
                "assessment_score": score_val if score_val is not None else ex.get("assessment_score"),
                "attempt_count": int(ex.get("attempt_count", 0)) + 1,
                "knowledge_gaps": list(knowledge_gaps or []),
                "completed_at": now if status == "completed" else ex.get("completed_at"),
                "updated_at": now,
            }
            return store.update("learning_progress", {"id": ex["id"]}, patch, actor_id=user_id, is_service_role=True)[0]
        return store.insert(
            "learning_progress",
            {
                "user_id": user_id,
                "learning_path_id": learning_path_id,
                "lesson_id": lesson_uuid,
                "status": status,
                "completion_percentage": pct,
                "assessment_score": score_val,
                "attempt_count": 1,
                "knowledge_gaps": list(knowledge_gaps or []),
                "started_at": now,
                "completed_at": now if status == "completed" else None,
                "updated_at": now,
            },
            actor_id=user_id,
            is_service_role=True,
        )

    def list_progress(self, user_id: str) -> list[dict[str, Any]]:
        if self.gateway.is_live:
            return list(
                self.gateway.raw_client.table("learning_progress")
                .select("*")
                .eq("user_id", user_id)
                .execute()
                .data
                or []
            )
        return self.gateway.memory_store.select(
            "learning_progress",
            filters={"user_id": user_id},
            actor_id=user_id,
            is_service_role=True,
        )
