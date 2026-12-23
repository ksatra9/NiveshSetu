"""Shared pytest fixtures: isolated SQLite DB, TestClient, and deterministic mock AI clients."""

import sys
from pathlib import Path
from typing import Any, Callable, TypeVar
import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ai.gemini_client import GeminiClient, set_gemini_client
from app.ai.sarvam_client import SarvamClient, set_sarvam_client
from app.config import get_settings
from app.database import Base, SupabaseGateway, get_db, set_supabase_gateway
from app.main import create_app

T = TypeVar("T", bound=BaseModel)


class MockGeminiClient(GeminiClient):
    """Deterministic test double for GeminiClient."""

    def __init__(
        self,
        structured_override: BaseModel | None = None,
        explanation_prefix: str = "[MockGemini] ",
    ) -> None:
        super().__init__(api_key="test-key", model="gemini-helium", demo_mode=True)
        self.structured_override = structured_override
        self.explanation_prefix = explanation_prefix
        self.calls: list[str] = []

    def generate_structured(
        self,
        prompt: str,
        response_schema: type[T],
        *,
        fallback_factory: Callable[[], T],
        system_instruction: str = "",
    ) -> tuple[T, bool]:
        self.calls.append(prompt)
        if self.structured_override is not None and isinstance(self.structured_override, response_schema):
            return self.structured_override, True
        return fallback_factory(), False

    def generate_explanation(
        self,
        prompt: str,
        *,
        fallback_text: str,
        system_instruction: str = "",
    ) -> tuple[str, bool]:
        self.calls.append(prompt)
        return f"{self.explanation_prefix}{fallback_text}", True


@pytest.fixture()
def db_session(tmp_path: Path):
    """Provide a fresh isolated SQLite session per test."""
    db_file = tmp_path / "test_niveshsetu.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    session: Session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture(autouse=True)
def mock_gemini():
    client = MockGeminiClient()
    set_gemini_client(client)
    yield client
    set_gemini_client(None)


@pytest.fixture(autouse=True)
def demo_sarvam():
    client = SarvamClient(api_key="", demo_mode=True)
    set_sarvam_client(client)
    yield client
    set_sarvam_client(None)


@pytest.fixture(autouse=True)
def in_memory_supabase(monkeypatch):
    # Test clients intentionally use the isolated synthetic store, even when a
    # developer's .env.local contains real Supabase credentials.
    monkeypatch.setattr(get_settings(), "DEMO_MODE", True)
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    yield gw
    set_supabase_gateway(None)


@pytest.fixture()
def client(db_session: Session, mock_gemini: MockGeminiClient, demo_sarvam: SarvamClient):
    """FastAPI TestClient wired to the isolated SQLite database and mock AI clients."""
    app = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
