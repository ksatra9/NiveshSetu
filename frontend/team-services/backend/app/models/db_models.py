"""SQLite ORM models for NiveshSetu AI."""

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserProfile(Base):
    """Stores learner profile preferences, fears, and goals."""

    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    income_type: Mapped[str] = mapped_column(String(50), default="salaried")
    monthly_income: Mapped[float | None] = mapped_column(Float, nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(20), default="en")
    knowledge_level: Mapped[str] = mapped_column(String(20), default="beginner")
    detected_fears_json: Mapped[str] = mapped_column(Text, default="[]")
    goals_json: Mapped[str] = mapped_column(Text, default="[]")
    consent_given: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class LearningProgress(Base):
    """Tracks per-lesson completion and scores for each user."""

    __tablename__ = "learning_progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_id", name="uq_user_lesson"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    lesson_id: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20), default="in_progress")
    score: Mapped[float] = mapped_column(Float, default=0.0)
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    incorrect_concepts_json: Mapped[str] = mapped_column(Text, default="[]")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class LifeSimulationSession(Base):
    """Persistent state for the 12-month Life Decision Simulator."""

    __tablename__ = "life_simulation_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    current_month: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="active")
    cash_savings: Mapped[float] = mapped_column(Float, default=25000.0)
    emergency_fund: Mapped[float] = mapped_column(Float, default=10000.0)
    virtual_investments: Mapped[float] = mapped_column(Float, default=0.0)
    debt: Mapped[float] = mapped_column(Float, default=0.0)
    monthly_income: Mapped[float] = mapped_column(Float, default=40000.0)
    monthly_expenses: Mapped[float] = mapped_column(Float, default=25000.0)
    goals_json: Mapped[str] = mapped_column(Text, default="{}")
    decision_history_json: Mapped[str] = mapped_column(Text, default="[]")
    learning_outcomes_json: Mapped[str] = mapped_column(Text, default="[]")
    state_history_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class AssessmentSession(Base):
    """Persistent state for interactive financial knowledge assessments."""

    __tablename__ = "assessment_sessions"

    session_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    difficulty: Mapped[str | None] = mapped_column(String(20), nullable=True)
    topics_json: Mapped[str] = mapped_column(Text, default="[]")
    question_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    answers_json: Mapped[str] = mapped_column(Text, default="{}")
    status: Mapped[str] = mapped_column(String(20), default="in_progress")
    literacy_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FinancialInsightRecord(Base):
    """Stores computed financial insight snapshots per user."""

    __tablename__ = "financial_insight_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    data_source: Mapped[str] = mapped_column(String(40), default="synthetic")
    metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    anomalies_json: Mapped[str] = mapped_column(Text, default="[]")
    trends_json: Mapped[str] = mapped_column(Text, default="{}")
    insights_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AgentConversation(Base):
    """SQLite conversation state for the central NiveshSetu AI Agent."""

    __tablename__ = "agent_conversations"

    conversation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    title: Mapped[str] = mapped_column(String(160), default="New Conversation")
    preferred_language: Mapped[str] = mapped_column(String(20), default="en")
    active_feature: Mapped[str | None] = mapped_column(String(64), nullable=True)
    financial_profile_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    learning_progress_json: Mapped[str] = mapped_column(Text, default="{}")
    active_simulation_json: Mapped[str] = mapped_column(Text, default="{}")
    assessment_state_json: Mapped[str] = mapped_column(Text, default="{}")
    context_summary: Mapped[str] = mapped_column(Text, default="")
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class AgentMessage(Base):
    """SQLite message log for the central NiveshSetu AI Agent."""

    __tablename__ = "agent_messages"

    message_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(String(64), index=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    sequence_number: Mapped[int] = mapped_column(Integer, default=1)
    role: Mapped[str] = mapped_column(String(20), default="user")
    content: Mapped[str] = mapped_column(Text, default="")
    original_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    translated_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String(20), default="en")
    intent: Mapped[str | None] = mapped_column(String(64), nullable=True)
    message_type: Mapped[str] = mapped_column(String(30), default="text")
    components_json: Mapped[str] = mapped_column(Text, default="[]")
    tool_calls_json: Mapped[str] = mapped_column(Text, default="[]")
    suggested_questions_json: Mapped[str] = mapped_column(Text, default="[]")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    simulation: Mapped[bool] = mapped_column(Boolean, default=False)
    audio_storage_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    client_message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AgentToolSummary(Base):
    """Sanitised SQLite tool execution audit summaries (no raw secrets/PII)."""

    __tablename__ = "agent_tool_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(String(64), index=True)
    message_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    tool_call_id: Mapped[str] = mapped_column(String(64))
    tool_name: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20), default="completed")
    execution_time_ms: Mapped[int] = mapped_column(Integer, default=0)
    sanitised_input_json: Mapped[str] = mapped_column(Text, default="{}")
    sanitised_output_summary_json: Mapped[str] = mapped_column(Text, default="{}")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
