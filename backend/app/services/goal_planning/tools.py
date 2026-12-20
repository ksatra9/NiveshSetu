"""Validated Gemini callable tools for Feature 9 — Financial Goal Planning."""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.core.exceptions import ConsentRequiredError
from app.database.repositories import ToolCallRepository
from app.schemas.goals import (
    CreateFinancialGoalToolArgs,
    GoalCompareRequest,
    GoalCreateRequest,
    GoalSimulateRequest,
    SimulateGoalToolArgs,
)
from app.services.goal_planning.service import (
    compare_goal_scenarios,
    create_financial_goal,
    simulate_goal_plan,
)

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "simulate_goal_plan": (
        SimulateGoalToolArgs,
        "Simulate an inflation-adjusted financial goal with deterministic Python math (never guarantees completion).",
    ),
    "compare_goal_scenarios": (
        SimulateGoalToolArgs,
        "Compare contribution and return-rate alternatives (including zero and negative returns) for a goal.",
    ),
    "create_financial_goal": (
        CreateFinancialGoalToolArgs,
        "Create a saved financial goal in Supabase ONLY AFTER the user explicitly confirms (user_confirmed=True).",
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {"type": "object", "properties": raw.get("properties", {}), "required": raw.get("required", [])}


def get_goal_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(name=name, description=desc, parameters_json_schema=_clean_schema(cls))
        for name, (cls, desc) in TOOL_SPECS.items()
    ]


def execute_goal_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown goal tool: '{tool_name}'.")
    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    status = "completed"
    error_msg: str | None = None
    try:
        args = validated.model_dump()
        if tool_name == "create_financial_goal":
            if not args.pop("user_confirmed", False):
                raise ConsentRequiredError(
                    "Please confirm with the user before saving or creating a financial goal."
                )
            return create_financial_goal(user_id, GoalCreateRequest(**args)).model_dump()
        if tool_name == "simulate_goal_plan":
            return simulate_goal_plan(
                GoalSimulateRequest(**args, conversation_id=conversation_id),
                authenticated_user_id=user_id,
                gemini_client=gemini_client,
            ).model_dump()
        return compare_goal_scenarios(
            GoalCompareRequest(**args, conversation_id=conversation_id),
            authenticated_user_id=user_id,
            gemini_client=gemini_client,
        ).model_dump()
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
                feature_type="goal_planning",
                input_parameters=validated.model_dump(),
                output_result={"status": status},
                status=status,
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                error_message=error_msg,
            )
