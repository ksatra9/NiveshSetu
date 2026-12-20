"""Repository helpers for Feature 12 — Multilingual AI Financial Companion."""

from typing import Any
from app.database.repositories import ProfileRepository


def update_preferred_language(user_id: str, preferred_language: str) -> dict[str, Any]:
    return ProfileRepository().upsert_profile(user_id, {"preferred_language": preferred_language})
