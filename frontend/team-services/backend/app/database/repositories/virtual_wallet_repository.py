"""Repository for Tables 22 & 24: virtual_wallets and append-only virtual_wallet_ledger."""

from decimal import Decimal
from typing import Any
from app.database.repositories.base import BaseRepository


class VirtualWalletRepository(BaseRepository):
    table_name = "virtual_wallets"

    def get_or_create_wallet(self, user_id: str) -> dict[str, Any]:
        rows = self._select(filters={"user_id": user_id}, limit=1)
        if rows:
            return rows[0]
        return self._insert(
            {
                "user_id": user_id,
                "virtual_cash_balance": 0.00,
                "total_virtual_contributions": 0.00,
                "currency": "INR",
                "is_virtual": True,
            },
            actor_id=user_id,
            is_service_role=True,
        )

    def record_entry(
        self,
        *,
        user_id: str,
        entry_type: str,
        amount: float | Decimal,
        idempotency_key: str,
        transaction_id: str | None = None,
        investment_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        wallet = self.get_or_create_wallet(user_id)
        if self.gateway.is_live:
            res = self.gateway.raw_client.rpc(
                "record_virtual_wallet_entry",
                {
                    "p_wallet_id": wallet["id"],
                    "p_user_id": user_id,
                    "p_entry_type": entry_type,
                    "p_amount": float(amount),
                    "p_idempotency_key": idempotency_key,
                    "p_transaction_id": transaction_id,
                    "p_investment_id": investment_id,
                    "p_metadata": metadata or {},
                },
            ).execute()
            return res.data if isinstance(res.data, dict) else res.data[0]

        return self.gateway.memory_store.record_virtual_wallet_entry(
            wallet_id=wallet["id"],
            user_id=user_id,
            entry_type=entry_type,
            amount=amount,
            idempotency_key=idempotency_key,
            transaction_id=transaction_id,
            investment_id=investment_id,
            metadata=metadata,
        )

    def list_ledger(self, user_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        wallet = self.get_or_create_wallet(user_id)
        if self.gateway.is_live:
            return list(
                self.gateway.raw_client.table("virtual_wallet_ledger")
                .select("*")
                .eq("wallet_id", wallet["id"])
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
                .data
                or []
            )
        return self.gateway.memory_store.select(
            "virtual_wallet_ledger",
            filters={"wallet_id": wallet["id"]},
            order_by="created_at",
            desc=True,
            limit=limit,
            is_service_role=True,
        )

    def reconcile_balance(self, user_id: str) -> dict[str, Any]:
        wallet = self.get_or_create_wallet(user_id)
        ledger = self.list_ledger(user_id, limit=10000)
        ledger_sum = sum((Decimal(str(e["amount"])) for e in ledger), Decimal("0.00")).quantize(Decimal("0.01"))
        wallet_bal = Decimal(str(wallet["virtual_cash_balance"])).quantize(Decimal("0.01"))
        return {
            "wallet_balance": float(wallet_bal),
            "ledger_sum": float(ledger_sum),
            "is_reconciled": wallet_bal == ledger_sum,
            "entry_count": len(ledger),
        }
