"""Validated Gemini callable tools for Feature 4 — Financial Emergency Simulator."""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.emergency import (
    CompareEmergencyToolArgs,
    EmergencyCompareRequest,
    EmergencySimulationRequest,
    SimulateEmergencyToolArgs,
)
from app.services.emergency_simulator.service import compare_emergency_scenarios, run_emergency_simulation

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "simulate_financial_emergency": (
        SimulateEmergencyToolArgs,
        "Run a deterministic 3-timeline emergency simulation (normal, unchanged SIP, safety SIP pause) for job loss, medical emergency, salary reduction, inflation, unexpected expense, business income reduction, or combined crisis.",
    ),
    "compare_emergency_scenarios": (
        CompareEmergencyToolArgs,
        "Compare multiple financial emergency scenarios side by side using deterministic monthly cashflow math.",
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {"type": "object", "properties": raw.get("properties", {}), "required": raw.get("required", [])}


def get_emergency_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(name=name, description=desc, parameters_json_schema=_clean_schema(cls))
        for name, (cls, desc) in TOOL_SPECS.items()
    ]


def execute_emergency_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown emergency tool: '{tool_name}'.")
    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    status = "completed"
    error_msg: str | None = None
    try:
        if tool_name == "simulate_financial_emergency":
            req = EmergencySimulationRequest(**validated.model_dump(), conversation_id=conversation_id)
            resp = run_emergency_simulation(req, authenticated_user_id=user_id, gemini_client=gemini_client)
        else:
            req_cmp = EmergencyCompareRequest(**validated.model_dump(), conversation_id=conversation_id)
            resp = compare_emergency_scenarios(req_cmp, authenticated_user_id=user_id, gemini_client=gemini_client)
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
                feature_type="emergency_simulator",
                input_parameters=validated.model_dump(),
                output_result={"status": status},
                status=status,
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                error_message=error_msg,
            )
