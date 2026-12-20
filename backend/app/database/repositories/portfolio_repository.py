"""Repository for Table 23: virtual_investments."""

from typing import Any
from app.database.repositories.base import BaseRepository
from app.database.supabase_client import utcnow_iso


class PortfolioRepository(BaseRepository):
    table_name = "virtual_investments"

    def list_holdings(self, user_id: str) -> list[dict[str, Any]]:
        return self._select(filters={"user_id": user_id}, order_by="updated_at", desc=True)

    def create_holding(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        return self._insert(
            {
                "user_id": user_id,
                "wallet_id": data["wallet_id"],
                "asset_type": data["asset_type"],
                "asset_name": data["asset_name"],
                "invested_amount": float(data["invested_amount"]),
                "virtual_units": float(data["virtual_units"]),
                "purchase_price": float(data["purchase_price"]),
                "current_price": float(data["current_price"]),
                "current_value": float(data["current_value"]),
                "price_as_of": data.get("price_as_of") or utcnow_iso(),
                "price_source": data.get("price_source", "synthetic_demo"),
                "is_virtual": True,
            },
            actor_id=user_id,
            is_service_role=True,
        )

    def update_holding(self, holding_id: str, user_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        rows = self._update({"id": holding_id, "user_id": user_id}, patch, actor_id=user_id, is_service_role=True)
        return rows[0] if rows else None
