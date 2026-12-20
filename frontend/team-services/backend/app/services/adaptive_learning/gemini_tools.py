"""Validated Gemini callable tool declarations for Adaptive Learning Journey.

Registers 3 callable tools:
- generate_learning_path
- select_next_lesson
- get_learning_progress

Pure Python determines all progression and prerequisites. Ownership (user_id)
is strictly bound server-side.
"""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.learning import (
    GenerateLearningPathToolArgs,
    GetLearningProgressToolArgs,
    LearningPathRequest,
    SelectNextLessonToolArgs,
)
from app.services.adaptive_learning.service import (
    generate_learning_path,
    get_learning_progress,
    select_next_lesson,
)

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "generate_learning_path": (
        GenerateLearningPathToolArgs,
        (
            "Build and persist a personalised, prerequisite-aware financial learning roadmap "
            "using deterministic rule-based progression (Beginner, Intermediate, Advanced). "
            "Gemini explains why lessons are useful; Python determines lesson order and progression. "
            "Never equates quiz scores with real-world financial readiness."
        ),
    ),
    "select_next_lesson": (
        SelectNextLessonToolArgs,
        (
            "Resume the user's in-progress lesson or pick the next prerequisite-ready lesson "
            "from saved progress and knowledge gaps, returning structured roadmap and button components."
        ),
    ),
    "get_learning_progress": (
        GetLearningProgressToolArgs,
        (
            "Retrieve the authenticated user's learning completion report, level progress, "
            "knowledge gaps, and revision recommendations strictly separated from financial readiness."
        ),
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {
        "type": "object",
        "properties": raw.get("properties", {}),
        "required": raw.get("required", []),
    }


def get_learning_tool_schemas() -> dict[str, dict[str, Any]]:
    return {name: _clean_schema(model_cls) for name, (model_cls, _) in TOOL_SPECS.items()}


def get_learning_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(
            name=name,
            description=desc,
            parameters_json_schema=_clean_schema(model_cls),
        )
        for name, (model_cls, desc) in TOOL_SPECS.items()
    ]


def get_learning_gemini_tool() -> Any:
    from google.genai import types

    return types.Tool(function_declarations=get_learning_tool_declarations())


def execute_learning_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    """Validate LLM tool args with Pydantic and execute the requested adaptive learning tool."""
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown adaptive learning tool: '{tool_name}'.")

    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    error_msg: str | None = None
    status = "completed"
    summary_target: str | None = None

    try:
        if tool_name == "generate_learning_path":
            args = validated  # type: ignore[assignment]
            req = LearningPathRequest(
                knowledge_level=args.knowledge_level,  # type: ignore[attr-defined]
                investment_experience=args.investment_experience,  # type: ignore[attr-defined]
                investment_fears=args.investment_fears,  # type: ignore[attr-defined]
                financial_goals=args.financial_goals,  # type: ignore[attr-defined]
                preferred_language=args.preferred_language,  # type: ignore[attr-defined]
            )
            resp = generate_learning_path(
                req,
                db=None,
                authenticated_user_id=user_id,
                gemini_client=gemini_client,
            )
            ordered = resp.calculated_results.get("ordered_lesson_ids", [])
            summary_target = ordered[0] if ordered else "completed"
            return {
                "feature": resp.feature,
                "calculated_results": resp.calculated_results,
                "educational_explanation": resp.educational_explanation,
                "chatbot_components": resp.calculated_results.get("chatbot_components", []),
                "available_actions": resp.available_actions,
                "warnings": resp.warnings,
            }

        if tool_name == "select_next_lesson":
            args = validated  # type: ignore[assignment]
            resp = select_next_lesson(
                None,
                user_id,
                gemini_client=gemini_client,
                authenticated_user_id=user_id,
                preferred_language=args.preferred_language,  # type: ignore[attr-defined]
            )
            nxt = resp.calculated_results.get("next_lesson")
            summary_target = nxt["lesson_id"] if nxt else "completed"
            return {
                "feature": resp.feature,
                "calculated_results": resp.calculated_results,
                "educational_explanation": resp.educational_explanation,
                "chatbot_components": resp.calculated_results.get("chatbot_components", []),
                "available_actions": resp.available_actions,
                "warnings": resp.warnings,
            }

        # get_learning_progress
        resp = get_learning_progress(None, user_id, authenticated_user_id=user_id)
        summary_target = f"completed:{resp.calculated_results['course_completion']['completed_count']}"
        return {
            "feature": resp.feature,
            "calculated_results": resp.calculated_results,
            "educational_explanation": resp.educational_explanation,
            "chatbot_components": resp.calculated_results.get("chatbot_components", []),
            "warnings": resp.warnings,
        }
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
                tool_name=tool_name,
                feature_type="adaptive_learning",
                input_parameters=validated.model_dump(),
                output_result={"status": status, "target": summary_target},
                status=status,
                execution_time_ms=elapsed_ms,
                error_message=error_msg,
            )
