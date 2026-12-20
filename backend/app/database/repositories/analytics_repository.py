"""Repository for Table 27: financial_analytics_snapshots."""

from typing import Any
from app.database.repositories.base import BaseRepository


class AnalyticsRepository(BaseRepository):
    table_name = "financial_analytics_snapshots"

    def save_snapshot(self, user_id: str, data: dict[str, Any]) -> dict[str, Any]:
        payload = {"user_id": user_id, **data}
        if self.gateway.is_live:
            return self.gateway.raw_client.table(self.table_name).upsert(
                payload, on_conflict="user_id,period_start,period_end"
            ).execute().data[0]
        existing = self._select(
            filters={
                "user_id": user_id,
                "period_start": data["period_start"],
                "period_end": data["period_end"],
            },
            limit=1,
        )
        if existing:
            return self._update({"id": existing[0]["id"]}, data, is_service_role=True)[0]
        return self._insert(payload, actor_id=user_id, is_service_role=True)

    def get_latest(self, user_id: str) -> dict[str, Any] | None:
        rows = self._select(filters={"user_id": user_id}, order_by="period_end", desc=True, limit=1)
        return rows[0] if rows else None

    def list_snapshots(self, user_id: str, *, limit: int = 12) -> list[dict[str, Any]]:
        return self._select(filters={"user_id": user_id}, order_by="period_end", desc=True, limit=limit)
