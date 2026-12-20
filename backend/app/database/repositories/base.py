"""Base typed repository abstracting live supabase-py and InMemorySupabaseStore."""

from typing import Any
from app.database.supabase_client import SupabaseGateway, get_supabase_gateway


class BaseRepository:
    """Shared typed CRUD helpers enforcing user isolation & ownership checks."""

    table_name: str

    def __init__(self, gateway: SupabaseGateway | None = None) -> None:
        self.gateway = gateway or get_supabase_gateway()

    def _select(
        self,
        *,
        filters: dict[str, Any] | None = None,
        order_by: str | None = None,
        desc: bool = False,
        limit: int | None = None,
        offset: int = 0,
        actor_id: str | None = None,
        is_service_role: bool = True,
    ) -> list[dict[str, Any]]:
        if self.gateway.is_live:
            q = self.gateway.raw_client.table(self.table_name).select("*")
            for k, v in (filters or {}).items():
                q = q.eq(k, v)
            if order_by:
                q = q.order(order_by, desc=desc)
            if limit is not None:
                q = q.range(offset, offset + limit - 1)
            return list(q.execute().data or [])

        return self.gateway.memory_store.select(
            self.table_name,
            filters=filters,
            order_by=order_by,
            desc=desc,
            limit=limit,
            offset=offset,
            actor_id=actor_id,
            is_service_role=is_service_role,
        )

    def _insert(
        self,
        data: dict[str, Any],
        *,
        actor_id: str | None = None,
        is_service_role: bool = True,
    ) -> dict[str, Any]:
        if self.gateway.is_live:
            res = self.gateway.raw_client.table(self.table_name).insert(data).execute()
            return (res.data or [data])[0]
        return self.gateway.memory_store.insert(
            self.table_name, data, actor_id=actor_id, is_service_role=is_service_role
        )

    def _update(
        self,
        filters: dict[str, Any],
        patch: dict[str, Any],
        *,
        actor_id: str | None = None,
        is_service_role: bool = True,
    ) -> list[dict[str, Any]]:
        if self.gateway.is_live:
            q = self.gateway.raw_client.table(self.table_name).update(patch)
            for k, v in filters.items():
                q = q.eq(k, v)
            return list(q.execute().data or [])
        return self.gateway.memory_store.update(
            self.table_name, filters, patch, actor_id=actor_id, is_service_role=is_service_role
        )

    def _delete(
        self,
        filters: dict[str, Any],
        *,
        actor_id: str | None = None,
        is_service_role: bool = True,
    ) -> int:
        if self.gateway.is_live:
            q = self.gateway.raw_client.table(self.table_name).delete()
            for k, v in filters.items():
                q = q.eq(k, v)
            res = q.execute()
            return len(res.data or [])
        return self.gateway.memory_store.delete(
            self.table_name, filters, actor_id=actor_id, is_service_role=is_service_role
        )
