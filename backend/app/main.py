"""FastAPI application entrypoint for NiveshSetu AI v2 (Supabase + Gemini Agent + Sarvam AI)."""

import importlib
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.ai.gemini_client import get_gemini_client
from app.ai.sarvam_client import get_sarvam_client
from app.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.database.legacy_compat import init_db
from app.database.supabase_client import get_supabase_gateway

settings = get_settings()

OPENAPI_TAGS = [
    {"name": "System", "description": "Health and service metadata."},
    {"name": "Auth & Profiles", "description": "Supabase Auth, profile, consent, and financial profile."},
    {"name": "Standalone Dashboards", "description": "5 AI-independent dashboards backed by Supabase repositories."},
    {"name": "Persistent Chat & Agent", "description": "Persistent conversations, SSE streaming, tool agent, and Sarvam voice."},
    {"name": "Fear Detection", "description": "Feature 1: Investment fear classification and activity mapping."},
    {"name": "Financial Education", "description": "Feature 2: Reviewed lessons and Gemini-personalised explanations."},
    {"name": "Adaptive Learning", "description": "Feature 3: Rule-based adaptive learning journey."},
    {"name": "Emergency Simulator", "description": "Feature 4: Deterministic 3-timeline emergency resilience simulator."},
    {"name": "Panic Simulator", "description": "Feature 5: Market crash volatility & recovery math simulator."},
    {"name": "Parallel Lives", "description": "Feature 6: Counterfactual Cash, FD, Gold, and Mutual Fund comparison."},
    {"name": "Life Decision Simulator", "description": "Feature 7: 12-month stateful financial education game."},
    {"name": "Scam Awareness", "description": "Feature 8: Financial fraud education and red-flag detection."},
    {"name": "Goal Planning", "description": "Feature 9: Inflation-adjusted financial goal planning engine."},
    {"name": "Financial Insights", "description": "Feature 10: Statistical transaction insights, anomalies, and round-ups."},
    {"name": "Financial Assessment", "description": "Feature 11: Adaptive multi-format financial literacy assessment."},
    {"name": "Multilingual Companion", "description": "Feature 12: Sarvam AI & Hinglish multilingual capabilities."},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize SQLite agent conversation tables and Supabase gateway
    if settings.APP_ENV == "production" and settings.DEMO_MODE:
        raise RuntimeError("Disable DEMO_MODE before starting production.")
    gateway = get_supabase_gateway()
    # Authenticated conversation state is stored in Supabase. SQLite tables are
    # only needed for the isolated local demo and legacy compatibility routes.
    if not gateway.is_live:
        init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            f"**Theme:** {settings.APP_THEME}\n\n"
            f"**Tagline:** {settings.APP_TAGLINE}\n\n"
            "Supabase PostgreSQL + FastAPI + Gemini Function-Calling Agent + Sarvam AI backend. "
            "All financial math is deterministic Python (`Decimal` / paise precision); "
            "all 5 standalone dashboards work independently of AI availability."
        ),
        openapi_tags=OPENAPI_TAGS,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    @app.get("/health", tags=["System"])
    def health_check() -> dict:
        gw = get_supabase_gateway()
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "demo_mode": settings.DEMO_MODE,
            "supabase_mode": "live" if gw.is_live else "in_memory_demo",
            "is_simulation": True,
        }

    @app.get("/api/health", tags=["System"], summary="Detailed backend & AI service health without secrets")
    def api_health_check() -> dict:
        gw = get_supabase_gateway()
        gem = get_gemini_client()
        sar = get_sarvam_client()
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "demo_mode": settings.DEMO_MODE,
            "gemini_mode": "live" if gem.is_live else "demo_fallback",
            "gemini_model": gem.model,
            "sarvam_mode": "live" if sar.is_live else "demo_fallback",
            "supabase_mode": "live" if gw.is_live else "in_memory_demo",
            "sqlite_conversations": "disabled" if gw.is_live else "enabled",
            "standalone_dashboards_ai_independent": True,
            "is_simulation": True,
        }

    @app.get("/api/health/ready")
    def readiness():
        from app.ai.tool_registry import AgentToolRegistry
        from fastapi.responses import JSONResponse
        gateway = get_supabase_gateway()
        available = settings.DEMO_MODE and settings.APP_ENV != "production"
        if gateway.is_live:
            try:
                gateway.raw_client.table("profiles").select("id").limit(0).execute()
                available = True
            except Exception:
                available = False
        return JSONResponse({
            "ready": available, "demo": settings.DEMO_MODE,
            "database": "memory" if settings.DEMO_MODE else ("reachable" if available else "unavailable"),
            "auth_configured": bool(settings.SUPABASE_URL and settings.SUPABASE_PUBLISHABLE_KEY),
            "gemini_configured": bool(settings.GEMINI_API_KEY),
            "sarvam_configured": bool(settings.SARVAM_API_KEY),
            "tools": len(AgentToolRegistry(user_id="health").allowlist),
        }, status_code=200 if available else 503)

    _mount_feature_routers(app)
    from app.routes.workspace import router
    app.include_router(router)
    from app.market import app as market
    app.include_router(market.router)
    return app


def _mount_feature_routers(app: FastAPI) -> None:
    router_specs = [
        ("app.routes.auth", "router"),
        ("app.routes.dashboards", "router"),
        ("app.routes.chat", "router"),
        ("app.routes.fear", "router"),
        ("app.routes.education", "router"),
        ("app.routes.learning", "router"),
        ("app.routes.emergency", "router"),
        ("app.routes.panic", "router"),
        ("app.routes.parallel", "router"),
        ("app.routes.life", "router"),
        ("app.routes.scam", "router"),
        ("app.routes.goals", "router"),
        ("app.routes.insights", "router"),
        ("app.routes.assessment", "router"),
        ("app.routes.multilingual", "router"),
    ]
    for module_name, attr in router_specs:
        try:
            mod = importlib.import_module(module_name)
            app.include_router(getattr(mod, attr))
        except ModuleNotFoundError as exc:
            if exc.name in (module_name, "app.routes"):
                continue
            raise


app = create_app()
