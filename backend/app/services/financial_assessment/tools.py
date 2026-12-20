"""Validated Gemini callable tools for Feature 11 — Interactive Financial Assessment."""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.assessment import (
    GetAssessmentResultsToolArgs,
    StartAssessmentRequest,
    StartAssessmentToolArgs,
    SubmitAnswerToolArgs,
)
from app.services.financial_assessment.service import (
    evaluate_answer,
    generate_assessment,
    generate_assessment_feedback,
)

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "start_financial_assessment": (
        StartAssessmentToolArgs,
        "Create a balanced multi-format financial literacy assessment session without leaking answer keys.",
    ),
    "submit_assessment_answer": (
        SubmitAnswerToolArgs,
        "Submit and deterministically grade one assessment answer (prevents duplicate submissions).",
    ),
    "get_assessment_results": (
        GetAssessmentResultsToolArgs,
        "Retrieve topic-wise financial literacy scores and weak-topic lesson recommendations.",
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {"type": "object", "properties": raw.get("properties", {}), "required": raw.get("required", [])}


def get_assessment_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(name=name, description=desc, parameters_json_schema=_clean_schema(cls))
        for name, (cls, desc) in TOOL_SPECS.items()
    ]


def execute_assessment_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    gemini_client: GeminiClient | None = None,
    db: Any = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    if db is None:
        from app.database import SessionLocal
        with SessionLocal() as session:
            return execute_assessment_tool(tool_name, user_id=user_id, conversation_id=conversation_id,
                arguments=arguments, gemini_client=gemini_client, db=session, log_tool_call=log_tool_call)
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown assessment tool: '{tool_name}'.")
    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    status = "completed"
    error_msg: str | None = None
    try:
        args = validated.model_dump()
        if tool_name == "start_financial_assessment":
            return generate_assessment(
                db,
                StartAssessmentRequest(**args, conversation_id=conversation_id),
                gemini_client=gemini_client,
                authenticated_user_id=user_id,
            ).model_dump()
        if tool_name == "submit_assessment_answer":
            return evaluate_answer(
                db,
                session_id=args["session_id"],
                question_id=args["question_id"],
                user_answer=args["user_answer"],
                authenticated_user_id=user_id,
            ).model_dump()
        from app.services.financial_assessment.service import require_owner
        require_owner(db, args["session_id"], user_id)
        return generate_assessment_feedback(db, args["session_id"], gemini_client=gemini_client).model_dump()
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
                feature_type="financial_assessment",
                input_parameters=validated.model_dump(),
                output_result={"status": status},
                status=status,
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                error_message=error_msg,
            )
