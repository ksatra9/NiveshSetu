"""Authorised structured context builder (NO RAG / NO vector databases)."""

from dataclasses import dataclass, field
from typing import Any
from app.ai.conversation_manager import ConversationManager
from app.config import get_settings
from app.database.repositories import (
    AssessmentRepository,
    FearRepository,
    FinancialProfileRepository,
    LearningRepository,
    LifeSimulationRepository,
)


def _approx_tokens(text: str) -> int:
    return max(1, len(text or "") // 4)


@dataclass
class AgentContext:
    user_id: str
    conversation_id: str
    preferred_language: str
    financial_profile: dict[str, Any]
    learning_progress: dict[str, Any]
    recent_fears: list[dict[str, Any]]
    active_simulation: dict[str, Any]
    assessment_state: dict[str, Any]
    context_summary: str = ""
    recent_messages: list[dict[str, Any]] = field(default_factory=list)

    def to_prompt_summary(self) -> str:
        """Render a compact, non-sensitive summary suitable for Gemini system context."""
        fp = self.financial_profile or {}
        lines = [f"Preferred language: {self.preferred_language}"]
        if self.context_summary:
            lines.append("Previous topic: " + self.context_summary[:250])
        if fp:
            lines.append(
                "Saved financial profile: "
                f"monthly_income=INR {fp.get('monthly_income', 0)}, "
                f"essential_expenses=INR {fp.get('monthly_essential_expenses', 0)}, "
                f"discretionary_expenses=INR {fp.get('monthly_discretionary_expenses', 0)}, "
                f"emi=INR {fp.get('monthly_emi', 0)}, "
                f"emergency_fund=INR {fp.get('emergency_fund', 0)}, "
                f"cash_savings=INR {fp.get('cash_savings', 0)}, "
                f"monthly_sip=INR {fp.get('monthly_sip', 0)}"
            )
        if self.recent_fears:
            fear_names = [f.get("primary_fear") for f in self.recent_fears if f.get("primary_fear")]
            if fear_names:
                lines.append(f"Previously detected concerns: {', '.join(fear_names[:3])}")
        if self.learning_progress:
            lines.append(
                f"Learning progress: completed={self.learning_progress.get('completed_count', 0)}, "
                f"active_path={self.learning_progress.get('active_path_title') or 'none'}"
            )
        if self.active_simulation:
            lines.append(
                f"Active simulation: type={self.active_simulation.get('type')}, "
                f"session_id={self.active_simulation.get('session_id')}, "
                f"month={self.active_simulation.get('current_month')}"
            )
        if self.assessment_state:
            lines.append(
                f"Active assessment: session_id={self.assessment_state.get('session_id')}, "
                f"status={self.assessment_state.get('status')}"
            )
        return "\n".join(lines)


class ContextManager:
    """Loads bounded, user-scoped state directly from structured repositories and SQLite."""

    def __init__(self, conversation_manager: ConversationManager | None = None) -> None:
        self.conversations = conversation_manager or ConversationManager()

    def build_context(
        self,
        *,
        user_id: str,
        conversation_id: str,
        language: str | None = None,
    ) -> AgentContext:
        settings = get_settings()
        conv = self.conversations.get_conversation(conversation_id, user_id)

        try:
            fp = FinancialProfileRepository().get_by_user(user_id) or {}
        except Exception:
            fp = {}

        try:
            learning_repo = LearningRepository()
            active_path = learning_repo.get_active_path(user_id) or {}
            progress_rows = learning_repo.list_progress(user_id) or []
            completed = [r for r in progress_rows if r.get("status") == "completed"]
            learning_snapshot = {
                "active_path_id": active_path.get("id"),
                "active_path_title": active_path.get("path_title"),
                "knowledge_level": active_path.get("knowledge_level"),
                "completed_count": len(completed),
                "total_tracked": len(progress_rows),
            }
        except Exception:
            learning_snapshot = conv.get("learning_progress") or {}

        try:
            fears = FearRepository().list_for_user(user_id, limit=3) or []
        except Exception:
            fears = []

        active_sim = dict(conv.get("active_simulation") or {})
        try:
            life_active = LifeSimulationRepository().get_active_session(user_id)
            if life_active:
                active_sim = {
                    "type": "life_decision",
                    "session_id": life_active.get("id") or life_active.get("session_id"),
                    "current_month": life_active.get("current_month"),
                    "status": life_active.get("status", "active"),
                }
        except Exception:
            pass

        assess_state = dict(conv.get("assessment_state") or {})
        try:
            sessions = AssessmentRepository().list_sessions(user_id, limit=3) or []
            in_prog = next((s for s in sessions if s.get("status") == "in_progress"), None)
            if in_prog:
                assess_state = {
                    "session_id": in_prog.get("id") or in_prog.get("session_id"),
                    "status": in_prog.get("status"),
                }
        except Exception:
            pass

        recent = self.conversations.list_recent_messages(
            conversation_id,
            user_id,
            limit=settings.CHAT_CONTEXT_MESSAGE_LIMIT,
        )
        bounded: list[dict[str, Any]] = []
        used = 0
        for msg in reversed(recent):
            t = _approx_tokens(msg.get("content", ""))
            if used + t > settings.CHAT_CONTEXT_TOKEN_BUDGET and bounded:
                break
            bounded.append(msg)
            used += t
        bounded.reverse()

        return AgentContext(
            user_id=user_id,
            conversation_id=conversation_id,
            preferred_language=language or conv.get("preferred_language") or "en",
            financial_profile=fp,
            learning_progress=learning_snapshot,
            recent_fears=fears,
            active_simulation=active_sim,
            assessment_state=assess_state,
            recent_messages=bounded,
            context_summary=conv.get("context_summary") or "",
        )
