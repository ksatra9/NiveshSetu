"""Database package exposing Supabase gateway, Auth, Storage, and legacy v1 compat."""

from app.database.legacy_compat import Base, SessionLocal, engine, get_db, init_db
from app.database.supabase_client import (
    DEMO_USER_ID,
    SupabaseGateway,
    get_store,
    get_supabase_client,
    get_supabase_gateway,
    set_supabase_gateway,
)

__all__ = [
    "Base",
    "SessionLocal",
    "engine",
    "get_db",
    "init_db",
    "DEMO_USER_ID",
    "SupabaseGateway",
    "get_store",
    "get_supabase_client",
    "get_supabase_gateway",
    "set_supabase_gateway",
]
