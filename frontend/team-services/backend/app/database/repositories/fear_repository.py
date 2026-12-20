"""Repository for Table 3: investment_fears."""

import logging
from typing import Any
from app.database.repositories.base import BaseRepository
from app.database.repositories.conversation_repository import ConversationRepository

logger = logging.getLogger(__name__)

_FEAR_MAP = {
    "fear_of_losing_money": "fear_of_losing_money",
    "lack_of_financial_knowledge": "lack_of_knowledge",
    "lack_of_knowledge": "lack_of_knowledge",
    "trust_in_fd_gold_only": "traditional_savings_preference",
    "traditional_savings_preference": "traditional_savings_preference",
    "fear_of_fraud": "fear_of_fraud",
    "insufficient_savings": "insufficient_savings",
    "irregular_income": "irregular_income",
    "fear_of_locking_money": "liquidity_concern",
    "liquidity_concern": "liquidity_concern",
    "previous_negative_experience": "previous_negative_experience",
    "fear_of_jargon": "financial_complexity",
    "financial_complexity": "financial_complexity",
    "fear_of_market_volatility": "fear_of_market_volatility",
}

_DB_TO_CANONICAL_MAP = {
    "fear_of_losing_money": "fear_of_losing_money",
    "lack_of_knowledge": "lack_of_financial_knowledge",
    "traditional_savings_preference": "trust_in_fd_gold_only",
    "fear_of_fraud": "fear_of_fraud",
    "insufficient_savings": "insufficient_savings",
    "irregular_income": "irregular_income",
    "liquidity_concern": "fear_of_locking_money",
    "previous_negative_experience": "previous_negative_experience",
    "financial_complexity": "fear_of_jargon",
    "fear_of_market_volatility": "fear_of_market_volatility",
}


def canonical_to_db_fear(fear_id: str) -> str:
    """Map a canonical fear category ID to the PostgreSQL CHECK constraint value."""
    return _FEAR_MAP.get((fear_id or "").strip(), "lack_of_knowledge")


def db_to_canonical_fear(db_fear: str) -> str:
    """Map a PostgreSQL investment_fears code back to the canonical catalog ID."""
    return _DB_TO_CANONICAL_MAP.get((db_fear or "").strip(), db_fear)


class FearRepository(BaseRepository):
    table_name = "investment_fears"

    def save(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        conversation_id = data.get("conversation_id")
        if conversation_id:
            # Verify the authenticated user owns the conversation before linking.
            ConversationRepository(gateway=self.gateway).get_owned(conversation_id, user_id)

        primary = canonical_to_db_fear(data.get("primary_fear", ""))
        raw_secondary = data.get("secondary_fears") or []
        secondary: list[str] = []
        for s in raw_secondary:
            mapped = _FEAR_MAP.get(str(s).strip(), str(s).strip())
            if mapped and mapped != primary and mapped not in secondary:
                secondary.append(mapped)

        try:
            confidence = float(data.get("confidence_score", 0.5))
        except (TypeError, ValueError):
            confidence = 0.5
        confidence = round(max(0.0, min(1.0, confidence)), 4)

        payload = {
            "user_id": user_id,
            "conversation_id": conversation_id,
            "primary_fear": primary,
            "secondary_fears": secondary,
            "confidence_score": confidence,
            "ai_explanation": data.get("ai_explanation"),
            "knowledge_gaps": list(dict.fromkeys(data.get("knowledge_gaps") or [])),
            "suggested_lessons": list(data.get("suggested_lessons") or []),
            "suggested_simulations": list(data.get("suggested_simulations") or []),
        }
        try:
            return self._insert(payload, actor_id=user_id, is_service_role=True)
        except Exception as exc:
            # Resilience if remote Supabase DB has not yet applied the updated CHECK constraint.
            msg = str(exc).lower()
            if (
                self.gateway.is_live
                and primary == "fear_of_market_volatility"
                and ("check" in msg or "constraint" in msg or "23514" in msg)
            ):
                logger.warning(
                    "Remote investment_fears constraint does not yet include 'fear_of_market_volatility'; "
                    "storing under 'fear_of_losing_money' with volatility retained in secondary_fears."
                )
                fallback_payload = {
                    **payload,
                    "primary_fear": "fear_of_losing_money",
                    "secondary_fears": list(dict.fromkeys(["fear_of_market_volatility", *secondary])),
                }
                return self._insert(fallback_payload, actor_id=user_id, is_service_role=True)
            raise

    def list_for_user(
        self,
        user_id: str,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        return self._select(
            filters={"user_id": user_id},
            order_by="created_at",
            desc=True,
            limit=limit,
            offset=offset,
            actor_id=user_id,
            is_service_role=True,
        )

    def get_latest_for_user(self, user_id: str) -> dict[str, Any] | None:
        rows = self.list_for_user(user_id, limit=1, offset=0)
        return rows[0] if rows else None

    def get_by_id_owned(self, fear_id: str, user_id: str) -> dict[str, Any] | None:
        rows = self._select(
            filters={"id": fear_id, "user_id": user_id},
            limit=1,
            actor_id=user_id,
            is_service_role=True,
        )
        return rows[0] if rows else None
