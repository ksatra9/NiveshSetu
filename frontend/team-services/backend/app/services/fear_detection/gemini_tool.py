"""Validated Gemini callable tool declaration for detect_investment_fear.

Exposes detect_investment_fear as a schema-validated google-genai FunctionDeclaration
and Tool. Ownership fields (user_id, conversation_id) are always bound server-side
and never accepted from LLM arguments.
"""

import time
import uuid
from typing import Any
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.fear import DetectInvestmentFearToolArgs, FearDetectRequest
from app.services.fear_detection.service import detect_investment_fear

TOOL_NAME = "detect_investment_fear"
TOOL_DESCRIPTION = (
    "Identify why a first-time investor hesitates to invest across 10 behavioural-finance "
    "categories (fear of losing money, lack of financial knowledge, trust in FD and gold only, "
    "fear of investment fraud, insufficient savings, irregular income, fear of locking money, "
    "previous negative investment experience, financial terminology complexity, and fear of "
    "market volatility). Returns non-diagnostic guidance, uncalibrated confidence estimate, "
    "supporting evidence, knowledge gaps, educational lessons, simulation recommendations, "
    "follow-up questions, and structured chatbot UI components. Does NOT diagnose psychological "
    "conditions or treat traditional savings preferences as irrational."
)


def _strip_pydantic_meta(schema: dict[str, Any]) -> dict[str, Any]:
    """Return a clean JSON schema dict accepted by google.genai FunctionDeclaration."""
    return {
        "type": "object",
        "properties": schema.get("properties", {}),
        "required": schema.get("required", ["user_input"]),
    }


def get_detect_investment_fear_schema() -> dict[str, Any]:
    """Return the JSON schema derived directly from DetectInvestmentFearToolArgs."""
    return _strip_pydantic_meta(DetectInvestmentFearToolArgs.model_json_schema())


def get_detect_investment_fear_declaration() -> Any:
    """Return a google.genai.types.FunctionDeclaration for detect_investment_fear."""
    from google.genai import types

    return types.FunctionDeclaration(
        name=TOOL_NAME,
        description=TOOL_DESCRIPTION,
        parameters_json_schema=get_detect_investment_fear_schema(),
    )


def get_detect_investment_fear_gemini_tool() -> Any:
    """Return a google.genai.types.Tool wrapping the detect_investment_fear declaration."""
    from google.genai import types

    return types.Tool(function_declarations=[get_detect_investment_fear_declaration()])


def execute_detect_investment_fear_tool(
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any],
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    """Validate LLM tool arguments and run detect_investment_fear scoped to user_id."""
    validated = DetectInvestmentFearToolArgs.model_validate(arguments)
    t0 = time.perf_counter()
    error_msg: str | None = None
    try:
        request = FearDetectRequest(
            user_input=validated.user_input,
            preferred_language=validated.preferred_language,
            onboarding_answers=validated.onboarding_answers,
            assessment_results=validated.assessment_results,
            conversation_id=conversation_id,
            persist=validated.persist,
        )
        response = detect_investment_fear(
            request,
            authenticated_user_id=user_id,
            gemini_client=gemini_client,
            persist=validated.persist,
        )
        result = {
            "feature": response.feature,
            "calculated_results": response.calculated_results,
            "educational_explanation": response.educational_explanation,
            "chatbot_components": response.calculated_results.get("chatbot_components", []),
            "available_actions": response.available_actions,
            "warnings": response.warnings,
        }
        status = "completed"
        return result
    except Exception as exc:
        error_msg = str(exc)
        status = "failed"
        raise
    finally:
        if log_tool_call and conversation_id:
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            ToolCallRepository().record(
                conversation_id=conversation_id,
                tool_call_identifier=f"tc_{uuid.uuid4().hex[:10]}",
                tool_name=TOOL_NAME,
                feature_type="fear_detection",
                input_parameters=validated.model_dump(),
                output_result={
                    "status": status,
                    "primary_fear": (
                        locals().get("result", {})
                        .get("calculated_results", {})
                        .get("primary_fear")
                    ),
                },
                status=status,
                execution_time_ms=elapsed_ms,
                error_message=error_msg,
            )
