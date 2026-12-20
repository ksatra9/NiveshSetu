"""Pydantic schemas for Feature 10 — Personalised Financial Insights."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class TransactionItem(BaseModel):
    date: str = Field(..., description="ISO date string YYYY-MM-DD")
    amount: float = Field(..., gt=0)
    type: Literal["credit", "debit", "transfer", "refund"]
    category: str = Field(..., min_length=1, max_length=60)
    description: str = Field(default="", max_length=200)
    channel: str = Field(default="upi", max_length=40)
    external_event_id: Optional[str] = None
    is_virtual: bool = False


class InsightsAnalyseRequest(BaseModel):
    user_id: Optional[str] = Field(default=None, max_length=64)
    consent_given: bool = Field(..., description="Explicit user consent required before processing financial data.")
    data_source: Literal[
        "synthetic",
        "user_manual",
        "consented_statement",
        "notification_reported",
    ] = "synthetic"
    transactions: Optional[list[TransactionItem]] = None
    manual_summary: Optional[dict[str, Any]] = None
    existing_emergency_fund: float = Field(default=0, ge=0)
    round_up_unit: Literal[10, 20, 50, 100] = 10
    use_demo_persona_id: Optional[str] = None
    conversation_id: Optional[str] = None
    preferred_language: str = "en"


class GenerateInsightsToolArgs(BaseModel):
    consent_given: bool = Field(..., description="True only after explicit user consent.")
    round_up_unit: Literal[10, 20, 50, 100] = 10
    preferred_language: str = "en"


class GetInsightsSummaryToolArgs(BaseModel):
    include_history: bool = False
