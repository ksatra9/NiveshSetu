"""Validated Gemini callable tools for Feature 10 — Personalised Financial Insights."""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.insights import (
    GenerateInsightsToolArgs,
    GetInsightsSummaryToolArgs,
    InsightsAnalyseRequest,
)
from app.services.financial_insights.service import generate_financial_insights, get_insights_summary

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "generate_financial_insights": (
        GenerateInsightsToolArgs,
        "Run deterministic NumPy/Pandas financial insights on consented transactions (excludes transfers/refunds/duplicates).",
    ),
    "get_insights_summary": (
        GetInsightsSummaryToolArgs,
        "Retrieve the authenticated user's latest saved financial insight summary.",
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {"type": "object", "properties": raw.get("properties", {}), "required": raw.get("required", [])}


def get_insights_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(name=name, description=desc, parameters_json_schema=_clean_schema(cls))
        for name, (cls, desc) in TOOL_SPECS.items()
    ]


def execute_insights_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown insights tool: '{tool_name}'.")
    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    status = "completed"
    error_msg: str | None = None
    try:
        if tool_name == "generate_financial_insights":
            return generate_financial_insights(
                None,
                InsightsAnalyseRequest(**validated.model_dump(), conversation_id=conversation_id),
                gemini_client=gemini_client,
                authenticated_user_id=user_id,
            ).model_dump()
        return get_insights_summary(None, user_id, authenticated_user_id=user_id).model_dump()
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
                feature_type="financial_insights",
                input_parameters=validated.model_dump(),
                output_result={"status": status},
                status=status,
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                error_message=error_msg,
            )
