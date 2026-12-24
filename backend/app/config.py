"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_ROOT.parent
# Local project-root settings take precedence over the older backend/.env file.
load_dotenv(PROJECT_ROOT / ".env.local", override=False)
load_dotenv(BACKEND_ROOT / ".env", override=False)


class Settings(BaseSettings):
    """Runtime settings for NiveshSetu AI backend."""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ROOT / ".env"), str(PROJECT_ROOT / ".env.local")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "NiveshSetu AI"
    APP_VERSION: str = "2.0.0"
    APP_ENV: str = "development"
    PUBLIC_APP_URL: str = ""
    APP_THEME: str = "Money that grows, for people who have never invested."
    APP_TAGLINE: str = "Experience investing before risking a single rupee."

    SUPABASE_URL: str = ""
    SUPABASE_PUBLISHABLE_KEY: str = ""
    SUPABASE_SECRET_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWKS_URL: str = ""

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    LIVE_AI: bool = False

    SARVAM_API_KEY: str = ""
    SARVAM_BASE_URL: str = "https://api.sarvam.ai"
    SARVAM_STT_MODEL: str = "saaras:v4"
    SARVAM_TTS_MODEL: str = "bulbul:v3"
    SARVAM_TRANSLATION_MODEL: str = "mayura:v1"

    DATABASE_URL: str = "sqlite:////tmp/niveshsetu.db" if os.getenv("VERCEL") else "sqlite:///./niveshsetu.db"
    # Live Supabase is the default when credentials are configured. Enable
    # DEMO_MODE explicitly only for an isolated synthetic local session.
    DEMO_MODE: bool = False
    ALLOWED_ORIGINS: str = "http://localhost:3000"
    CHAT_CONTEXT_MESSAGE_LIMIT: int = 20
    CHAT_CONTEXT_TOKEN_BUDGET: int = 12000
    VOICE_RETENTION_ENABLED: bool = False

    AGENT_MAX_TOOL_ROUNDS: int = 5
    AGENT_MAX_TOOL_CALLS_PER_TURN: int = 8
    AGENT_TOOL_TIMEOUT_SECONDS: float = 15.0
    AGENT_TOOL_MAX_RETRIES: int = 1
    GEMINI_TIMEOUT_SECONDS: float = 25.0

    DATA_DIR: Path = Path(__file__).resolve().parent / "data"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def supabase_backend_key(self) -> str:
        # Readiness history requires server-only writes.
        return self.SUPABASE_SECRET_KEY or self.SUPABASE_SERVICE_ROLE_KEY

    @property
    def supabase_configured(self) -> bool:
        return bool(self.SUPABASE_URL and self.supabase_backend_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
