"""Pydantic schemas for Feature 3 — Adaptive Learning Journey."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, model_validator

DifficultyLevel = Literal["beginner", "intermediate", "advanced"]


class AdaptiveProgressionConfig(BaseModel):
    """Configurable rule-based progression thresholds (educational design assumptions)."""

    revisit_below_pct: float = Field(
        default=50.0,
        ge=0.0,
        le=99.0,
        description="Scores strictly below this threshold trigger revisiting fundamentals.",
    )
    unlock_min_pct: float = Field(
        default=80.0,
        ge=1.0,
        le=100.0,
        description="Scores at or above this threshold mark mastery and unlock the next topic.",
    )
    gap_threshold_pct: float = Field(
        default=70.0,
        ge=0.0,
        le=100.0,
        description="Assessment topic scores below this threshold are flagged as knowledge gaps.",
    )
    level_upgrade_min_avg_pct: float = Field(
        default=80.0,
        ge=1.0,
        le=100.0,
        description="Average score needed to recommend moving up a learning level.",
    )
    level_downgrade_below_avg_pct: float = Field(
        default=50.0,
        ge=0.0,
        le=99.0,
        description="Average score below which difficulty steps down or reinforces fundamentals.",
    )

    @model_validator(mode="after")
    def _validate_threshold_order(self) -> "AdaptiveProgressionConfig":
        if self.revisit_below_pct >= self.unlock_min_pct:
            raise ValueError("revisit_below_pct must be strictly lower than unlock_min_pct.")
        if self.level_downgrade_below_avg_pct >= self.level_upgrade_min_avg_pct:
            raise ValueError("level_downgrade_below_avg_pct must be strictly lower than level_upgrade_min_avg_pct.")
        return self


class LearningPathRequest(BaseModel):
    """Input payload for POST /api/learning/path supporting all 8 adaptive inputs."""

    user_id: Optional[str] = Field(
        default=None,
        max_length=64,
        description="Optional legacy user ID for offline SQLite demos; ignored for Supabase Auth when Bearer token is present.",
    )
    investment_experience: Optional[str] = Field(
        default="never_invested",
        description="e.g., never_invested, fd_gold_only, beginner, experienced.",
    )
    knowledge_level: DifficultyLevel = "beginner"
    investment_fears: list[str] = Field(default_factory=list)
    completed_lessons: list[str] = Field(default_factory=list)
    assessment_scores: dict[str, float] = Field(
        default_factory=dict,
        description="Topic -> score percentage (0..100).",
    )
    incorrect_answers: list[str] = Field(
        default_factory=list,
        description="Topics or lesson IDs with incorrect quiz/assessment responses.",
    )
    financial_goals: list[str] = Field(default_factory=list)
    readiness_indicators: Optional[dict[str, Any]] = Field(
        default=None,
        description="Real-world financial readiness indicators (emergency_fund_months, has_high_interest_debt, income_stability).",
    )
    preferred_language: str = "en"
    path_title: Optional[str] = Field(default=None, max_length=160)
    progression_config: Optional[AdaptiveProgressionConfig] = None
    include_user_context: bool = True


class CompleteLessonRequest(BaseModel):
    """Input payload for POST /api/learning/complete."""

    user_id: Optional[str] = Field(default=None, max_length=64)
    lesson_id: str = Field(..., min_length=1, max_length=64)
    score: float = Field(..., ge=0.0, le=100.0)
    incorrect_concepts: list[str] = Field(default_factory=list)
    preferred_language: str = "en"
    progression_config: Optional[AdaptiveProgressionConfig] = None


class AdaptLearningRequest(BaseModel):
    """Input payload for POST /api/learning/adapt to adjust difficulty and revision plan."""

    user_id: Optional[str] = Field(default=None, max_length=64)
    current_level: Optional[DifficultyLevel] = None
    recent_scores: list[float] = Field(default_factory=list)
    assessment_scores: dict[str, float] = Field(default_factory=dict)
    incorrect_answers: list[str] = Field(default_factory=list)
    investment_fears: list[str] = Field(default_factory=list)
    completed_lessons: list[str] = Field(default_factory=list)
    readiness_indicators: Optional[dict[str, Any]] = None
    preferred_language: str = "en"
    progression_config: Optional[AdaptiveProgressionConfig] = None


# --- Validated Gemini Tool Argument Schemas (server binds user_id) ---


class GenerateLearningPathToolArgs(BaseModel):
    """Arguments exposed to Gemini for generate_learning_path."""

    knowledge_level: DifficultyLevel = Field(default="beginner", description="Starting learning level.")
    investment_experience: Optional[str] = Field(default="never_invested", description="Investment experience level.")
    investment_fears: list[str] = Field(default_factory=list, description="Detected investment fear category IDs.")
    financial_goals: list[str] = Field(default_factory=list, description="Financial goals.")
    preferred_language: str = Field(default="en", description="Preferred language: en, hi, mr, or hinglish.")


class SelectNextLessonToolArgs(BaseModel):
    """Arguments exposed to Gemini for select_next_lesson."""

    preferred_language: str = Field(default="en", description="Language for explaining why the next lesson helps.")


class GetLearningProgressToolArgs(BaseModel):
    """Arguments exposed to Gemini for get_learning_progress."""

    include_readiness_note: bool = Field(
        default=True,
        description="Always keep course completion distinct from financial readiness.",
    )
