"""Common response envelope shared across all 12 NiveshSetu AI modules."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

DEFAULT_SIMULATION_DISCLAIMER = (
    "Virtual educational simulation only. No real money, payment, or investment is executed. "
    "Market-linked returns are never guaranteed and this is not personalised investment advice."
)


class ActionItem(BaseModel):
    """Represents a suggested next action or endpoint call for the user."""

    action_id: str
    label: str
    description: str
    target_endpoint: Optional[str] = None
    payload_hint: Optional[dict[str, Any]] = None


class FeatureResponse(BaseModel):
    """Standard structured API response envelope required across every feature.

    Exposes both legacy v1 keys (`calculated_results`, `educational_explanation`, `is_simulation`)
    and shared v2 contract aliases (`data`, `message`, `components`, `suggested_questions`, `simulation`).
    """

    feature: str
    status: Literal["success", "partial", "error"] = "success"
    message: str = ""
    data: Any = Field(default_factory=dict)
    components: list[dict[str, Any]] = Field(default_factory=list)
    suggested_questions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    simulation: bool = True

    # Legacy v1 fields preserved for full backward compatibility
    input_assumptions: dict[str, Any] = Field(default_factory=dict)
    calculated_results: Any = Field(default_factory=dict)
    educational_explanation: str = ""
    chart_data: Optional[Any] = None
    available_actions: list[dict[str, Any]] = Field(default_factory=list)
    is_simulation: bool = True
    simulation_disclaimer: str = DEFAULT_SIMULATION_DISCLAIMER


def build_response(
    *,
    feature: str,
    input_assumptions: dict[str, Any],
    calculated_results: Any,
    educational_explanation: str,
    chart_data: Optional[Any] = None,
    available_actions: Optional[list[dict[str, Any]]] = None,
    warnings: Optional[list[str]] = None,
    components: Optional[list[dict[str, Any]]] = None,
    suggested_questions: Optional[list[str]] = None,
    status: Literal["success", "partial", "error"] = "success",
    is_simulation: bool = True,
    simulation_disclaimer: str = DEFAULT_SIMULATION_DISCLAIMER,
) -> FeatureResponse:
    """Helper enforcing consistent structure for every feature service."""
    from app.schemas.chat import validate_safe_components

    resolved_components = components
    if resolved_components is None and isinstance(calculated_results, dict):
        raw_c = calculated_results.get("chatbot_components")
        if isinstance(raw_c, list):
            resolved_components = raw_c
    safe_components = validate_safe_components(resolved_components or [])

    return FeatureResponse(
        feature=feature,
        status=status,
        message=educational_explanation,
        data=calculated_results,
        components=safe_components,
        suggested_questions=list(suggested_questions or []),
        warnings=warnings or [],
        simulation=is_simulation,
        input_assumptions=input_assumptions,
        calculated_results=calculated_results,
        educational_explanation=educational_explanation,
        chart_data=chart_data,
        available_actions=available_actions or [],
        is_simulation=is_simulation,
        simulation_disclaimer=simulation_disclaimer,
    )
