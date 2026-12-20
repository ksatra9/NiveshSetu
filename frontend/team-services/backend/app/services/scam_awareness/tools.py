"""Validated Gemini callable tools for Feature 8 — Investment Scam Awareness."""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.scam import (
    AnalyseSuspiciousMessageToolArgs,
    EvaluateScamDecisionToolArgs,
    GetScamScenarioToolArgs,
)
from app.services.scam_awareness.service import (
    evaluate_scam_decision,
    get_scam_scenario,
    identify_scam_warning_signs,
)

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "analyse_suspicious_message": (
        AnalyseSuspiciousMessageToolArgs,
        "Analyse untrusted suspicious investment text for educational warning signs without opening URLs or requesting OTP/PIN.",
    ),
    "evaluate_scam_decision": (
        EvaluateScamDecisionToolArgs,
        "Evaluate a user's choice on a fictional scam awareness scenario and record the attempt safely.",
    ),
    "get_scam_scenario": (
        GetScamScenarioToolArgs,
        "Fetch fictional scam education scenario(s) WITHOUT exposing backend-only answer keys.",
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {"type": "object", "properties": raw.get("properties", {}), "required": raw.get("required", [])}


def get_scam_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(name=name, description=desc, parameters_json_schema=_clean_schema(cls))
        for name, (cls, desc) in TOOL_SPECS.items()
    ]


def execute_scam_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown scam tool: '{tool_name}'.")
    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    status = "completed"
    error_msg: str | None = None
    try:
        args = validated.model_dump()
        if tool_name == "analyse_suspicious_message":
            return identify_scam_warning_signs(
                args["message_text"],
                channel=args.get("channel", "unknown"),
                gemini_client=gemini_client,
                preferred_language=args.get("preferred_language", "en"),
            ).model_dump()
        if tool_name == "evaluate_scam_decision":
            return evaluate_scam_decision(
                args["scenario_id"],
                args["selected_option_id"],
                assessment_answer=args.get("assessment_answer"),
                gemini_client=gemini_client,
                authenticated_user_id=user_id,
                conversation_id=conversation_id,
                preferred_language=args.get("preferred_language", "en"),
            ).model_dump()
        return {"feature": "scam_awareness", "scenarios": get_scam_scenario(args.get("scenario_id"), public=True)}
    except Exception as exc:
        status = "failed"
        error_msg = str(exc)
        raise
    finally:
        if log_tool_call and conversation_id:
            ToolCallRepository().record(
                conversation_id=conversation_id,
                tool_call_identifier=f"tc_{uuid.uuid4().hex[:10]}",
                tool_name=tool_name,
                feature_type="scam_awareness",
                input_parameters=validated.model_dump(),
                output_result={"status": status},
                status=status,
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                error_message=error_msg,
            )
