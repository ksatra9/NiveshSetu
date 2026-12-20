"""Validated Gemini callable tools for Feature 5 — Investment Panic Simulator."""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.panic import (
    EvaluatePanicDecisionToolArgs,
    PanicDecisionRequest,
    PanicSimulateRequest,
    SimulatePanicToolArgs,
)
from app.services.panic_simulator.service import evaluate_panic_decision, simulate_market_crash

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "simulate_market_crash": (
        SimulatePanicToolArgs,
        "Simulate a hypothetical 10%–50% market decline with exact recovery math and 5 illustrative paths (never guarantees recovery).",
    ),
    "evaluate_panic_decision": (
        EvaluatePanicDecisionToolArgs,
        "Evaluate a virtual investor decision (sell, hold, add capital, review liquidity, review risk tolerance) neutrally without assuming recovery.",
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {"type": "object", "properties": raw.get("properties", {}), "required": raw.get("required", [])}


def get_panic_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(name=name, description=desc, parameters_json_schema=_clean_schema(cls))
        for name, (cls, desc) in TOOL_SPECS.items()
    ]


def execute_panic_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown panic tool: '{tool_name}'.")
    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    status = "completed"
    error_msg: str | None = None
    try:
        if tool_name == "simulate_market_crash":
            resp = simulate_market_crash(
                PanicSimulateRequest(**validated.model_dump(), conversation_id=conversation_id),
                authenticated_user_id=user_id,
                gemini_client=gemini_client,
            )
        else:
            resp = evaluate_panic_decision(
                PanicDecisionRequest(**validated.model_dump(), conversation_id=conversation_id),
                authenticated_user_id=user_id,
                gemini_client=gemini_client,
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
                feature_type="panic_simulator",
                input_parameters=validated.model_dump(),
                output_result={"status": status},
                status=status,
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                error_message=error_msg,
            )
