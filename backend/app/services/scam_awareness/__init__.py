"""Independent Investment Scam Awareness module exports."""

from app.services.scam_awareness.service import (
    analyse_suspicious_message,
    calculate_scam_awareness_score,
    evaluate_scam_decision,
    generate_scam_awareness_feedback,
    get_scam_history,
    get_scam_scenario,
    identify_scam_warning_signs,
    list_public_scam_scenarios,
)
from app.services.scam_awareness.tools import execute_scam_tool, get_scam_tool_declarations

__all__ = [
    "get_scam_scenario",
    "list_public_scam_scenarios",
    "identify_scam_warning_signs",
    "analyse_suspicious_message",
    "evaluate_scam_decision",
    "generate_scam_awareness_feedback",
    "calculate_scam_awareness_score",
    "get_scam_history",
    "get_scam_tool_declarations",
    "execute_scam_tool",
]
