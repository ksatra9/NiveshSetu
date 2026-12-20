"""Pydantic schemas for Feature 8 — Investment Scam Awareness."""

from typing import Optional
from pydantic import BaseModel, Field


class ScamAnalyseRequest(BaseModel):
    message_text: str = Field(..., min_length=5, max_length=3000, description="Suspicious offer text (do NOT paste real OTPs or PINs).")
    channel: str = Field(default="unknown", max_length=50)
    conversation_id: Optional[str] = None
    preferred_language: str = "en"


class ScamDecisionRequest(BaseModel):
    scenario_id: str = Field(..., min_length=1, max_length=64)
    selected_option_id: str = Field(..., min_length=1, max_length=64)
    assessment_answer: Optional[str] = None
    conversation_id: Optional[str] = None
    preferred_language: str = "en"


class AnalyseSuspiciousMessageToolArgs(BaseModel):
    message_text: str = Field(..., min_length=5, max_length=3000, description="Untrusted suspicious message to analyse safely (never open URLs).")
    channel: str = Field(default="unknown", max_length=50)
    preferred_language: str = "en"


class EvaluateScamDecisionToolArgs(BaseModel):
    scenario_id: str = Field(..., min_length=1, max_length=64)
    selected_option_id: str = Field(..., min_length=1, max_length=64)
    assessment_answer: Optional[str] = None
    preferred_language: str = "en"


class GetScamScenarioToolArgs(BaseModel):
    scenario_id: Optional[str] = Field(default=None, description="Optional fictional scenario ID; omit to list public scenarios.")
