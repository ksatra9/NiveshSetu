"""Pydantic schemas for Feature 6 — Parallel Financial Lives Simulator."""

from typing import Optional
from pydantic import BaseModel, Field


class ScenarioRates(BaseModel):
    positive: float = Field(..., ge=-50, le=40)
    neutral: float = Field(..., ge=-50, le=40)
    negative: float = Field(..., ge=-50, le=40)


class ParallelLivesRequest(BaseModel):
    initial_savings: float = Field(default=50000, ge=0)
    monthly_contribution: float = Field(default=5000, ge=0)
    duration_years: int = Field(default=10, ge=1, le=40)
    inflation_rate_pct: float = Field(default=6.0, ge=0, le=20)
    cash_return_pct: float = Field(default=3.0, ge=0, le=12)
    fd_return_pct: float = Field(default=6.8, ge=0, le=15)
    gold_returns: ScenarioRates = Field(
        default_factory=lambda: ScenarioRates(positive=11.0, neutral=8.0, negative=2.0)
    )
    mutual_fund_returns: ScenarioRates = Field(
        default_factory=lambda: ScenarioRates(positive=14.0, neutral=10.5, negative=-2.0)
    )
    fees_pct: dict[str, float] = Field(
        default_factory=lambda: {"cash": 0.0, "fd": 0.0, "gold": 0.5, "mutual_fund": 1.0}
    )
    hypothetical_tax_rate_pct: dict[str, float] = Field(
        default_factory=lambda: {"cash": 0.0, "fd": 10.0, "gold": 12.5, "mutual_fund": 12.5}
    )
    conversation_id: Optional[str] = None
    preferred_language: str = "en"


class ParallelScenariosRequest(ParallelLivesRequest):
    run_monte_carlo: bool = False
    monte_carlo_runs: int = Field(default=200, ge=50, le=1000)
    monte_carlo_seed: int = Field(default=42, ge=0)


class CompareParallelLivesToolArgs(BaseModel):
    initial_savings: float = Field(default=50000, ge=0)
    monthly_contribution: float = Field(default=5000, ge=0)
    duration_years: int = Field(default=10, ge=1, le=40)
    inflation_rate_pct: float = Field(default=6.0, ge=0, le=20)
    fd_return_pct: float = Field(default=6.8, ge=0, le=15)
    preferred_language: str = "en"


class SimulateReturnScenariosToolArgs(CompareParallelLivesToolArgs):
    run_monte_carlo: bool = False
    monte_carlo_runs: int = Field(default=200, ge=50, le=1000)
