"""Repository helpers for Feature 10 — Personalised Financial Insights."""

from typing import Any
from app.database.repositories import InsightRepository, TransactionRepository


def list_user_insights(user_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
    return InsightRepository().list_for_user(user_id, limit=limit)


def list_user_transactions(user_id: str, *, limit: int = 200) -> list[dict[str, Any]]:
    return TransactionRepository().list_for_user(user_id, limit=limit)
