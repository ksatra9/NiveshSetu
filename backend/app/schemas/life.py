"""Pydantic schemas for Feature 7 — Life Decision Simulator."""

from typing import Optional
from pydantic import BaseModel, Field


class StartLifeSimRequest(BaseModel):
    user_id: Optional[str] = Field(default=None, max_length=64)
    starting_cash: float = Field(default=25000, ge=0)
    starting_emergency_fund: float = Field(default=10000, ge=0)
    starting_investments: float = Field(default=0, ge=0)
    starting_debt: float = Field(default=0, ge=0)
    monthly_income: float = Field(default=40000, ge=0)
    monthly_expenses: float = Field(default=25000, ge=0)
    essential_expenses: Optional[float] = Field(default=None, ge=0)
    discretionary_expenses: Optional[float] = Field(default=None, ge=0)
    goal_name: str = Field(default="Emergency & Starter Goal", max_length=120)
    goal_target: float = Field(default=100000, gt=0)
    conversation_id: Optional[str] = None
    preferred_language: str = "en"


class LifeDecisionRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=64)
    option_id: str = Field(..., min_length=1, max_length=64)
    idempotency_key: Optional[str] = Field(default=None, max_length=120)
    preferred_language: str = "en"


class RestartLifeSimRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=64)
    goal_name: str = Field(default="Emergency & Starter Goal", max_length=120)
    goal_target: float = Field(default=100000, gt=0)


class StartLifeSimulationToolArgs(BaseModel):
    starting_cash: float = Field(default=25000, ge=0)
    starting_emergency_fund: float = Field(default=10000, ge=0)
    monthly_income: float = Field(default=40000, ge=0)
    monthly_expenses: float = Field(default=25000, ge=0)
    goal_name: str = Field(default="Emergency & Starter Goal", max_length=120)
    goal_target: float = Field(default=100000, gt=0)
    preferred_language: str = "en"


class ApplyLifeDecisionToolArgs(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=64)
    option_id: str = Field(..., min_length=1, max_length=64)
    idempotency_key: Optional[str] = None
    preferred_language: str = "en"


class GetLifeReportToolArgs(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=64)
