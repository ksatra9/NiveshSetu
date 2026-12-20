"""Repository for Table 4: financial_lessons.

Hard safety invariant: generated or starter educational content MUST NOT
automatically be marked as reviewed (`is_reviewed = FALSE`).
"""

from typing import Any
from app.database.repositories.base import BaseRepository
from app.database.supabase_client import utcnow_iso


class EducationRepository(BaseRepository):
    table_name = "financial_lessons"

    def list_lessons(self, *, only_reviewed: bool = True, difficulty: str | None = None) -> list[dict[str, Any]]:
        rows = self._select(is_service_role=not only_reviewed, actor_id="public" if only_reviewed else None)
        if only_reviewed:
            rows = [r for r in rows if r.get("is_reviewed") is True]
        if difficulty:
            rows = [r for r in rows if r.get("difficulty") == difficulty]
        return rows

    def list_all_lessons(
        self,
        *,
        difficulty: str | None = None,
        category: str | None = None,
    ) -> list[dict[str, Any]]:
        """Service-role lookup returning both starter/draft and reviewed lessons."""
        rows = self._select(is_service_role=True)
        if difficulty:
            rows = [r for r in rows if str(r.get("difficulty", "")).lower() == difficulty.lower()]
        if category:
            rows = [r for r in rows if str(r.get("category", "")).lower() == category.lower()]
        return rows

    def get_by_code(self, lesson_code: str) -> dict[str, Any] | None:
        rows = self._select(filters={"lesson_code": lesson_code}, limit=1, is_service_role=True)
        return rows[0] if rows else None

    def get_by_id(self, lesson_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"id": lesson_id}, limit=1, is_service_role=True)
        return rows[0] if rows else None

    def upsert_lesson(
        self,
        data: dict[str, Any],
        *,
        force_unreviewed: bool = True,
    ) -> dict[str, Any]:
        """Insert or update a lesson in public.financial_lessons.

        Enforces `is_reviewed = False` whenever `force_unreviewed=True` (default)
        so AI-generated educational content can never auto-approve itself.
        """
        lesson_code = str(data["lesson_code"]).strip()
        existing = self.get_by_code(lesson_code)
        is_reviewed = False if force_unreviewed else bool(data.get("is_reviewed", False))
        next_version = int(existing.get("content_version", 1)) + 1 if existing else int(data.get("content_version", 1))
        now = utcnow_iso()

        record = {
            "lesson_code": lesson_code,
            "title": str(data["title"]).strip(),
            "category": str(data.get("category", "general")).strip(),
            "difficulty": str(data.get("difficulty", "beginner")).strip().lower(),
            "description": str(data.get("description") or data.get("title") or "").strip(),
            "content": dict(data.get("content") or {}),
            "learning_objectives": list(data.get("learning_objectives") or []),
            "real_life_example": data.get("real_life_example"),
            "related_simulation": data.get("related_simulation"),
            "estimated_minutes": max(1, min(180, int(data.get("estimated_minutes", 6)))),
            "is_reviewed": is_reviewed,
            "content_version": max(1, next_version),
            "updated_at": now,
        }
        if existing:
            return self._update({"lesson_code": lesson_code}, record, is_service_role=True)[0]
        record["created_at"] = now
        return self._insert(record, is_service_role=True)

    def save_generated_lesson(self, data: dict[str, Any]) -> dict[str, Any]:
        """Persist generated educational content strictly as unreviewed (`is_reviewed=False`)."""
        return self.upsert_lesson(data, force_unreviewed=True)
