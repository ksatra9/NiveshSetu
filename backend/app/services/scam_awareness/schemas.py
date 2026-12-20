"""Schema exports for Feature 8 — Investment Scam Awareness."""

from app.schemas.scam import (
    AnalyseSuspiciousMessageToolArgs,
    EvaluateScamDecisionToolArgs,
    GetScamScenarioToolArgs,
    ScamAnalyseRequest,
    ScamDecisionRequest,
)

__all__ = [
    "ScamAnalyseRequest",
    "ScamDecisionRequest",
    "AnalyseSuspiciousMessageToolArgs",
    "EvaluateScamDecisionToolArgs",
    "GetScamScenarioToolArgs",
]
