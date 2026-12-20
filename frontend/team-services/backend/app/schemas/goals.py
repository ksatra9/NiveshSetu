"""Pydantic schemas for Feature 9 — Financial Goal Planning."""

from typing import Literal, Optional
from pydantic import BaseModel, Field

GoalType = Literal[
    "vehicle",
    "education",
    "house",
    "emergency_savings",
    "marriage",
    "retirement",
    "business",
    "custom",
]
GoalPriority = Literal["low", "medium", "high", "critical"]
GoalStatus = Literal["active", "paused", "achieved", "archived"]


class GoalSimulateRequest(BaseModel):
    goal_type: GoalType = "emergency_savings"
    goal_name: Optional[str] = None
    target_amount: float = Field(..., gt=0, description="Goal cost in today's INR.")
    existing_savings: float = Field(default=0, ge=0)
    target_duration_years: float = Field(..., gt=0, le=50)
    monthly_contribution: float = Field(default=0, ge=0)
    assumed_inflation_pct: float = Field(default=6.0, ge=0, le=20)
    hypothetical_return_pct: float = Field(default=10.0, ge=-20, le=25)
    monthly_income: Optional[float] = Field(default=None, gt=0)
    monthly_expenses: Optional[float] = Field(default=None, ge=0)
    conversation_id: Optional[str] = None
    preferred_language: str = "en"


class GoalCompareRequest(GoalSimulateRequest):
    alternative_monthly_contributions: list[float] = Field(default_factory=list)
    alternative_return_rates: list[float] = Field(default_factory=list)


class GoalCreateRequest(BaseModel):
    goal_name: str = Field(..., min_length=2, max_length=120)
    goal_type: GoalType = "custom"
    target_amount: float = Field(..., gt=0)
    current_savings: float = Field(default=0, ge=0)
    monthly_contribution: float = Field(default=0, ge=0)
    target_date: Optional[str] = Field(default=None, description="ISO date YYYY-MM-DD")
    priority: GoalPriority = "medium"
    status: GoalStatus = "active"


class GoalUpdateRequest(BaseModel):
    goal_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    target_amount: Optional[float] = Field(default=None, gt=0)
    current_savings: Optional[float] = Field(default=None, ge=0)
    monthly_contribution: Optional[float] = Field(default=None, ge=0)
    target_date: Optional[str] = None
    priority: Optional[GoalPriority] = None
    status: Optional[GoalStatus] = None


class SimulateGoalToolArgs(BaseModel):
    goal_type: GoalType = "emergency_savings"
    goal_name: Optional[str] = None
    target_amount: float = Field(..., gt=0)
    existing_savings: float = Field(default=0, ge=0)
    target_duration_years: float = Field(..., gt=0, le=50)
    monthly_contribution: float = Field(default=0, ge=0)
    assumed_inflation_pct: float = Field(default=6.0, ge=0, le=20)
    hypothetical_return_pct: float = Field(default=10.0, ge=-20, le=25)
    preferred_language: str = "en"


class CreateFinancialGoalToolArgs(BaseModel):
    goal_name: str = Field(..., min_length=2, max_length=120)
    goal_type: GoalType = "custom"
    target_amount: float = Field(..., gt=0)
    current_savings: float = Field(default=0, ge=0)
    monthly_contribution: float = Field(default=0, ge=0)
    target_date: Optional[str] = None
    priority: GoalPriority = "medium"
    user_confirmed: bool = Field(
        default=False,
        description="Must be True only AFTER the user explicitly confirms saving/creating the goal.",
    )
