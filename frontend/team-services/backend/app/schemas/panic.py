"""Pydantic schemas for Feature 5 — Investment Panic Simulator."""

from typing import Literal, Optional
from pydantic import BaseModel, Field

CrashLevel = Literal[10, 20, 30, 40, 50]
PanicDecision = Literal[
    "sell_investments",
    "continue_holding",
    "invest_additional",
    "review_liquidity_requirements",
    "review_needs_and_risk",
]
RecoveryPathId = Literal[
    "fast_recovery",
    "slow_recovery",
    "sideways_market",
    "further_decline",
    "partial_recovery",
]


class PanicSimulateRequest(BaseModel):
    portfolio_initial_value: float = Field(..., gt=0)
    crash_percentage: CrashLevel = 20
    monthly_sip: float = Field(default=0, ge=0)
    emergency_fund_months: float = Field(default=6.0, ge=0)
    goal_horizon_years: float = Field(default=5.0, ge=0.25, le=50)
    horizon_months: int = Field(default=24, ge=6, le=60)
    transaction_cost_pct: float = Field(default=0.0, ge=0, le=5.0, description="Optional explicit hypothetical exit/entry cost %.")
    assumed_recovery_path: Optional[RecoveryPathId] = None
    conversation_id: Optional[str] = None
    preferred_language: str = "en"


class PanicDecisionRequest(PanicSimulateRequest):
    decision: PanicDecision
    additional_investment: float = Field(default=0, ge=0)


class PanicCompareRequest(PanicSimulateRequest):
    additional_investment: float = Field(default=5000, ge=0)


class SimulatePanicToolArgs(BaseModel):
    portfolio_initial_value: float = Field(default=10000, gt=0)
    crash_percentage: CrashLevel = 30
    horizon_months: int = Field(default=24, ge=6, le=60)
    transaction_cost_pct: float = Field(default=0.0, ge=0, le=5.0)
    preferred_language: str = "en"


class EvaluatePanicDecisionToolArgs(BaseModel):
    portfolio_initial_value: float = Field(default=10000, gt=0)
    crash_percentage: CrashLevel = 30
    decision: PanicDecision
    additional_investment: float = Field(default=0, ge=0)
    emergency_fund_months: float = Field(default=6.0, ge=0)
    goal_horizon_years: float = Field(default=5.0, ge=0.25, le=50)
    transaction_cost_pct: float = Field(default=0.0, ge=0, le=5.0)
    preferred_language: str = "en"
