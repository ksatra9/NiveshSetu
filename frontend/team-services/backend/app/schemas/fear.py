"""Pydantic schemas for Feature 1 — Investment Fear Detection."""

from typing import Any, Optional
from pydantic import BaseModel, Field


class FearDetectRequest(BaseModel):
    """Input payload accepted by POST /api/fear/detect and detect_investment_fear()."""

    user_input: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        description="Natural-language message describing investment hesitation or concern.",
    )
    onboarding_answers: Optional[dict[str, Any]] = Field(
        default=None,
        description="Optional onboarding questionnaire answers (e.g., income_type, savings_preference, past_loss).",
    )
    assessment_results: Optional[dict[str, Any]] = Field(
        default=None,
        description="Optional financial knowledge assessment summary (literacy_score, weak_topics, estimated_level).",
    )
    financial_profile: Optional[dict[str, Any]] = Field(
        default=None,
        description=(
            "Optional financial profile snapshot. When authenticated, the server-loaded authorised "
            "financial_profiles record takes precedence."
        ),
    )
    previous_fears: Optional[list[dict[str, Any]]] = Field(
        default=None,
        description="Optional prior fear detection summaries. Enriched from investment_fears when authenticated.",
    )
    conversation_id: Optional[str] = Field(
        default=None,
        description="Optional owned conversation ID for reading recent messages and linking the persisted fear record.",
    )
    user_id: Optional[str] = Field(
        default=None,
        description="Legacy informational field. Never trusted for Supabase Auth or data access.",
    )
    preferred_language: str = Field(default="en", description="Language preference: en, hi, mr, or hinglish.")
    include_user_context: bool = Field(
        default=True,
        description="When authenticated, enrich input from authorised profiles, financial_profiles, assessments, and prior fears.",
    )
    persist: bool = Field(
        default=True,
        description="When authenticated, persist the fear assessment into public.investment_fears.",
    )


class FearStructuredAIOutput(BaseModel):
    """Schema passed directly to Gemini structured output."""

    primary_fear: str = Field(..., description="Primary fear category ID from the allowed list.")
    secondary_fears: list[str] = Field(default_factory=list, description="Up to 3 secondary fear category IDs.")
    confidence_estimate: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Uncalibrated AI model confidence estimate (0 to 1).",
    )
    supporting_explanation: str = Field(
        ...,
        description="Calm, respectful, non-diagnostic educational explanation grounded in the user's input.",
    )
    financial_knowledge_gaps: list[str] = Field(default_factory=list, description="Detected financial topic gap keys.")
    supporting_evidence: list[str] = Field(
        default_factory=list,
        description="Short phrases or facts from the user's message/context supporting the classification.",
    )
    suggested_followup_questions: list[str] = Field(
        default_factory=list,
        description="Empathetic clarifying and simulation-offer follow-up questions.",
    )
    is_concern_broad_or_unclear: bool = Field(
        default=False,
        description="True when the user expresses general hesitation without naming the specific worry.",
    )


class FearRecommendationItem(BaseModel):
    """Structured recommendation entry for a lesson or interactive simulation."""

    id: str
    title: str
    description: str
    target_endpoint: Optional[str] = None
    button_label: str


class FearCategoryInfo(BaseModel):
    """Public metadata for a single reviewed investment fear category."""

    id: str
    db_code: str
    label: str
    description: str
    knowledge_gaps: list[str] = Field(default_factory=list)
    educational_topics: list[str] = Field(default_factory=list)
    lesson_ids: list[str] = Field(default_factory=list)
    simulation_ids: list[str] = Field(default_factory=list)
    recommended_features: list[str] = Field(default_factory=list)
    suggested_activity: str = ""


class FearHistoryRecord(BaseModel):
    """Normalized record returned from public.investment_fears."""

    id: str
    user_id: str
    conversation_id: Optional[str] = None
    primary_fear: str
    primary_fear_db: str
    primary_fear_label: str
    secondary_fears: list[str] = Field(default_factory=list)
    confidence_score: float
    ai_explanation: Optional[str] = None
    knowledge_gaps: list[str] = Field(default_factory=list)
    suggested_lessons: list[str] = Field(default_factory=list)
    suggested_simulations: list[str] = Field(default_factory=list)
    created_at: Optional[str] = None


class DetectInvestmentFearToolArgs(BaseModel):
    """Strictly validated arguments exposed to Gemini for the detect_investment_fear tool.

    Server-verified user_id and conversation_id are intentionally excluded so the model
    cannot spoof ownership.
    """

    user_input: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        description="The user's message expressing hesitation, worry, or preference about investing.",
    )
    preferred_language: str = Field(
        default="en",
        description="Language of the explanation and follow-up questions: 'en', 'hi', 'mr', or 'hinglish'.",
    )
    onboarding_answers: Optional[dict[str, Any]] = Field(
        default=None,
        description="Optional onboarding questionnaire responses relevant to investment comfort.",
    )
    assessment_results: Optional[dict[str, Any]] = Field(
        default=None,
        description="Optional financial knowledge assessment summary.",
    )
    persist: bool = Field(
        default=True,
        description="Whether to persist the detected fear record in the authenticated user's history.",
    )
