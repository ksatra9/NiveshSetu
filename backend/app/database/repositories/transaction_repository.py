"""Repository for Table 20: transactions (deduplication & non-verified notification guard)."""

from typing import Any
from app.database.repositories.base import BaseRepository
from app.database.supabase_client import ConflictError, utcnow_iso


class TransactionRepository(BaseRepository):
    table_name = "transactions"

    def add_transaction(self, user_id: str, data: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        """Insert a transaction idempotently. Returns (row, created_new)."""
        source = data.get("source", "manual_entry")
        # Mandatory safety rule: notification-reported payments are NEVER bank-verified
        is_verified = False if source == "paytm_notification" else bool(data.get("is_verified", False))
        payload = {
            "user_id": user_id,
            "external_event_id": data.get("external_event_id"),
            "amount": float(data["amount"]),
            "transaction_type": data["transaction_type"],
            "category": data["category"],
            "merchant_name": data.get("merchant_name"),
            "payment_method": data.get("payment_method", "upi"),
            "transaction_status": data.get("transaction_status", "completed"),
            "source": source,
            "virtual_roundup_amount": float(data.get("virtual_roundup_amount", 0.0)),
            "is_verified": is_verified,
            "is_synthetic": bool(data.get("is_synthetic", source == "synthetic")),
            "transaction_at": data.get("transaction_at") or utcnow_iso(),
        }
        try:
            return self._insert(payload, actor_id=user_id, is_service_role=True), True
        except Exception as exc:
            if not isinstance(exc, ConflictError) and getattr(exc, "code", None) != "23505":
                raise
            rows = self._select(
                filters={
                    "user_id": user_id,
                    "source": source,
                    "external_event_id": payload["external_event_id"],
                },
                limit=1,
            )
            if not rows:
                raise
            return rows[0], False

    def list_for_user(self, user_id: str, *, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        return self._select(
            filters={"user_id": user_id},
            order_by="transaction_at",
            desc=True,
            limit=limit,
            offset=offset,
        )
