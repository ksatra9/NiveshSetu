"""Validated Gemini callable tools for Feature 7 — Life Decision Simulator."""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.life import (
    ApplyLifeDecisionToolArgs,
    GetLifeReportToolArgs,
    StartLifeSimRequest,
    StartLifeSimulationToolArgs,
)
from app.services.life_decision.service import (
    generate_annual_review,
    start_life_simulation,
    update_virtual_financial_state,
)

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "start_life_simulation": (
        StartLifeSimulationToolArgs,
        "Start a new 12-month virtual financial life simulation persisted atomically in Supabase.",
    ),
    "apply_life_decision": (
        ApplyLifeDecisionToolArgs,
        "Apply a monthly decision with idempotency protection and deterministic Python state updates.",
    ),
    "get_life_simulation_report": (
        GetLifeReportToolArgs,
        "Retrieve the balanced 5-pillar financial resilience report for a life simulation session.",
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {"type": "object", "properties": raw.get("properties", {}), "required": raw.get("required", [])}


def get_life_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(name=name, description=desc, parameters_json_schema=_clean_schema(cls))
        for name, (cls, desc) in TOOL_SPECS.items()
    ]


def execute_life_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown life simulation tool: '{tool_name}'.")
    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    status = "completed"
    error_msg: str | None = None
    try:
        if tool_name == "start_life_simulation":
            resp = start_life_simulation(
                None,
                StartLifeSimRequest(**validated.model_dump(), conversation_id=conversation_id),
                authenticated_user_id=user_id,
            )
        elif tool_name == "apply_life_decision":
            args = validated.model_dump()
            resp = update_virtual_financial_state(
                None,
                args["session_id"],
                args["option_id"],
                gemini_client=gemini_client,
                authenticated_user_id=user_id,
                idempotency_key=args.get("idempotency_key"),
                preferred_language=args.get("preferred_language", "en"),
            )
        else:
            args = validated.model_dump()
            resp = generate_annual_review(
                None,
                args["session_id"],
                gemini_client=gemini_client,
                authenticated_user_id=user_id,
            )
        return resp.model_dump()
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
                feature_type="life_decision",
                input_parameters=validated.model_dump(),
                output_result={"status": status},
                status=status,
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                error_message=error_msg,
            )
