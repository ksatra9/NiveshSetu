"""Pydantic schemas for Feature 4 — Financial Emergency Simulator."""

from typing import Literal, Optional
from pydantic import BaseModel, Field

EmergencyType = Literal[
    "job_loss",
    "medical_emergency",
    "salary_reduction",
    "inflation",
    "unexpected_expense",
    "business_income_reduction",
    "combined_crisis",
]


class EmergencyBaseParams(BaseModel):
    monthly_income: float = Field(..., ge=0)
    essential_expenses: float = Field(..., ge=0)
    discretionary_expenses: float = Field(default=0, ge=0)
    emi: float = Field(default=0, ge=0)
    emergency_savings: float = Field(..., ge=0, description="Accessible liquid emergency fund.")
    accessible_cash_savings: float = Field(default=0, ge=0, description="Additional accessible cash savings.")
    monthly_sip: float = Field(default=0, ge=0)
    existing_investments: float = Field(default=0, ge=0, description="Separate non-emergency virtual investments.")
    emergency_duration_months: int = Field(default=3, ge=1, le=24)
    emergency_cost: float = Field(default=0, ge=0)
    salary_cut_pct: float = Field(default=30.0, ge=0, le=100)
    business_cut_pct: float = Field(default=35.0, ge=0, le=100)
    inflation_shock_pct: float = Field(default=12.0, ge=0, le=100)
    safety_buffer_months: int = Field(default=3, ge=1, le=12, description="Configurable emergency reserve threshold.")
    horizon_months: int = Field(default=12, ge=3, le=36)
    annual_investment_return_pct: float = Field(default=8.0, ge=-20, le=25)
    conversation_id: Optional[str] = None
    preferred_language: str = "en"
    use_profile_defaults: bool = False


class EmergencySimulationRequest(EmergencyBaseParams):
    emergency_type: EmergencyType = "job_loss"


class EmergencyCompareRequest(EmergencyBaseParams):
    scenario_types: list[EmergencyType] = Field(
        default_factory=lambda: ["job_loss", "medical_emergency", "business_income_reduction", "combined_crisis"],
        min_length=1,
    )


class SimulateEmergencyToolArgs(BaseModel):
    emergency_type: EmergencyType = "job_loss"
    monthly_income: float = Field(default=35000, ge=0)
    essential_expenses: float = Field(default=22000, ge=0)
    discretionary_expenses: float = Field(default=0, ge=0)
    emi: float = Field(default=5000, ge=0)
    emergency_savings: float = Field(default=50000, ge=0)
    accessible_cash_savings: float = Field(default=0, ge=0)
    monthly_sip: float = Field(default=2000, ge=0)
    emergency_duration_months: int = Field(default=3, ge=1, le=24)
    emergency_cost: float = Field(default=0, ge=0)
    safety_buffer_months: int = Field(default=3, ge=1, le=12)
    preferred_language: str = "en"


class CompareEmergencyToolArgs(BaseModel):
    monthly_income: float = Field(default=35000, ge=0)
    essential_expenses: float = Field(default=22000, ge=0)
    emi: float = Field(default=5000, ge=0)
    emergency_savings: float = Field(default=50000, ge=0)
    monthly_sip: float = Field(default=2000, ge=0)
    scenario_types: list[EmergencyType] = Field(
        default_factory=lambda: ["job_loss", "medical_emergency", "salary_reduction", "business_income_reduction", "combined_crisis"]
    )
    preferred_language: str = "en"
