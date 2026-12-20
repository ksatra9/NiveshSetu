"""Pydantic schemas for the five standalone AI-independent dashboard modules."""

from typing import Literal, Optional
from pydantic import BaseModel, Field


class DigitalTwinRequest(BaseModel):
    years: int = Field(default=5, ge=1, le=30)
    assumed_annual_return_pct: float = Field(default=8.0, ge=-10, le=20)
    assumed_inflation_pct: float = Field(default=6.0, ge=0, le=15)
    monthly_sip_override: Optional[float] = Field(default=None, ge=0)


class VirtualDepositRequest(BaseModel):
    amount: float = Field(..., ge=0.01, le=1000000, multiple_of=0.01)
    idempotency_key: str = Field(..., min_length=1, max_length=120)


class VirtualInvestRequest(BaseModel):
    asset_type: Literal["index_basket", "debt_basket", "gold_synthetic", "fd_synthetic", "liquid_cash"] = "index_basket"
    amount: float = Field(..., ge=0.01, le=1000000, multiple_of=0.01)
    idempotency_key: str = Field(..., min_length=1, max_length=120)


class AdaptiveSIPPlanRequest(BaseModel):
    plan_name: str = Field(default="Safety-First Virtual SIP", max_length=120)
    target_monthly_amount: float = Field(..., ge=0)
    minimum_amount: float = Field(default=500, ge=0)
    maximum_amount: float = Field(..., ge=0)
    emergency_reserve_months: float = Field(default=3.0, ge=0, le=24)


class AdaptiveSIPComputeRequest(BaseModel):
    contribution_month: str = Field(..., description="YYYY-MM-01")
    monthly_income: float = Field(..., ge=0)
    monthly_expenses: float = Field(..., ge=0)
    emergency_fund: Optional[float] = Field(default=None, ge=0)


class TransactionIngestItem(BaseModel):
    external_event_id: Optional[str] = None
    amount: float = Field(..., ge=0.01, le=1e11, multiple_of=0.01)
    transaction_type: Literal["credit", "debit"]
    category: str = Field(..., min_length=1, max_length=60)
    merchant_name: Optional[str] = None
    payment_method: str = "upi"
    source: Literal["paytm_notification", "manual_entry", "statement_upload", "synthetic"] = "manual_entry"
    transaction_at: Optional[str] = None
    round_up_unit: Literal[10, 20, 50, 100] = 10
    credit_virtual_roundup: bool = True


class TransactionIngestRequest(BaseModel):
    transactions: list[TransactionIngestItem] = Field(..., min_length=1, max_length=500)
    period_start: str = "2026-09-01"
    period_end: str = "2026-11-30"
