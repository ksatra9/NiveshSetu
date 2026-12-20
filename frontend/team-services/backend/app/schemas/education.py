"""Pydantic schemas for Feature 2 — Personalised Financial Education."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

KnowledgeLevel = Literal["beginner", "intermediate", "advanced"]


class ExplainConceptRequest(BaseModel):
    """Input payload for POST /api/education/explain."""

    concept: str = Field(..., min_length=2, max_length=200)
    lesson_id: Optional[str] = None
    user_profile: Optional[dict[str, Any]] = None
    knowledge_level: KnowledgeLevel = "beginner"
    preferred_language: str = "en"
    occupation: Optional[str] = None
    monthly_income: Optional[float] = Field(default=None, ge=0)
    monthly_expenses: Optional[float] = Field(default=None, ge=0)
    savings: Optional[float] = Field(default=None, ge=0)
    investment_experience: Optional[str] = None
    investment_fears: Optional[list[str]] = None
    financial_goals: Optional[list[str]] = None
    completed_lessons: Optional[list[str]] = None
    consent_given: bool = Field(
        default=False,
        description="Must be True before personal financial figures are used in hypothetical examples.",
    )
    conversation_id: Optional[str] = None
    include_user_context: bool = True


class PersonaliseLessonRequest(BaseModel):
    """Input payload for POST /api/education/personalise supporting all 10 personalisation inputs."""

    lesson_id: str = Field(..., min_length=2, max_length=80)
    occupation: Optional[str] = Field(default=None, description="e.g., small merchant, salaried, freelancer, gig worker.")
    monthly_income: Optional[float] = Field(default=None, ge=0, description="Monthly income in INR (used only with consent).")
    monthly_expenses: Optional[float] = Field(default=None, ge=0, description="Monthly expenses in INR (used only with consent).")
    savings: Optional[float] = Field(default=None, ge=0, description="Current savings in INR (used only with consent).")
    investment_experience: Optional[str] = Field(default=None, description="e.g., never_invested, fd_gold_only, beginner.")
    knowledge_level: KnowledgeLevel = "beginner"
    investment_fears: Optional[list[str]] = None
    financial_goals: Optional[list[str]] = None
    preferred_language: str = "en"
    completed_lessons: Optional[list[str]] = None
    consent_given: bool = Field(
        default=False,
        description="Explicit consent allowing personal income/expenses/savings to shape hypothetical examples.",
    )
    conversation_id: Optional[str] = None
    include_user_context: bool = True
    persist_generated: bool = Field(
        default=False,
        description="When True, stores the generated lesson draft in financial_lessons with is_reviewed=False.",
    )
    user_profile: Optional[dict[str, Any]] = None


# --- Validated Gemini Tool Argument Schemas (never expose user_id or conversation_id) ---


class GetFinancialLessonToolArgs(BaseModel):
    """Arguments exposed to Gemini for get_financial_lesson."""

    lesson_id: str = Field(..., min_length=2, max_length=80, description="Lesson ID such as LES_DIVERSIFICATION or LES_INFLATION.")
    preferred_language: str = Field(default="en", description="Preferred language: en, hi, mr, or hinglish.")


class PersonaliseFinancialLessonToolArgs(BaseModel):
    """Arguments exposed to Gemini for personalise_financial_lesson."""

    lesson_id: str = Field(..., min_length=2, max_length=80, description="Target lesson ID to personalise.")
    occupation: Optional[str] = Field(default=None, description="User occupation (e.g. small merchant, salaried, freelancer).")
    monthly_income: Optional[float] = Field(default=None, ge=0, description="Monthly income in INR (used only when consent_given=True).")
    monthly_expenses: Optional[float] = Field(default=None, ge=0, description="Monthly expenses in INR (used only when consent_given=True).")
    savings: Optional[float] = Field(default=None, ge=0, description="Current savings in INR (used only when consent_given=True).")
    investment_experience: Optional[str] = Field(default=None, description="User investment experience level.")
    knowledge_level: KnowledgeLevel = Field(default="beginner", description="Financial knowledge level.")
    investment_fears: Optional[list[str]] = Field(default=None, description="Known investment fear category IDs.")
    financial_goals: Optional[list[str]] = Field(default=None, description="User financial goal labels.")
    preferred_language: str = Field(default="en", description="Language preference: en, hi, mr, or hinglish.")
    completed_lessons: Optional[list[str]] = Field(default=None, description="Lesson IDs already completed by the user.")
    consent_given: bool = Field(
        default=False,
        description="Whether user explicitly consented to using personal income/expenses/savings in examples.",
    )


class ExplainFinancialConceptToolArgs(BaseModel):
    """Arguments exposed to Gemini for explain_financial_concept."""

    concept: str = Field(..., min_length=2, max_length=200, description="Financial concept to explain in plain language.")
    lesson_id: Optional[str] = Field(default=None, description="Optional lesson ID grounding the explanation.")
    occupation: Optional[str] = Field(default=None, description="Optional user occupation for relatable analogies.")
    monthly_income: Optional[float] = Field(default=None, ge=0, description="Optional monthly income in INR (requires consent_given=True).")
    knowledge_level: KnowledgeLevel = Field(default="beginner", description="Financial knowledge level.")
    preferred_language: str = Field(default="en", description="Language preference: en, hi, mr, or hinglish.")
    consent_given: bool = Field(default=False, description="Whether user consented to using personal figures.")
