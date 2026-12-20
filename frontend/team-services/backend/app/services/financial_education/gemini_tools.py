"""Validated Gemini callable tool declarations for Personalised Financial Education.

Registers 3 callable tools:
- get_financial_lesson
- personalise_financial_lesson
- explain_financial_concept

Ownership fields (user_id, conversation_id) are always bound server-side.
"""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.database.repositories import ToolCallRepository
from app.schemas.education import (
    ExplainConceptRequest,
    ExplainFinancialConceptToolArgs,
    GetFinancialLessonToolArgs,
    PersonaliseFinancialLessonToolArgs,
    PersonaliseLessonRequest,
)
from app.services.financial_education.service import (
    explain_financial_concept,
    get_financial_lesson,
    personalise_financial_lesson,
)

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "get_financial_lesson": (
        GetFinancialLessonToolArgs,
        (
            "Retrieve a structured starter financial education lesson by lesson_id "
            "(e.g., LES_INFLATION, LES_DIVERSIFICATION, LES_SIP) including learning objective, "
            "explanation, analogy, risks, interactive activity, related simulation, knowledge check, "
            "summary, and suggested next topic. Never recommends specific securities."
        ),
    ),
    "personalise_financial_lesson": (
        PersonaliseFinancialLessonToolArgs,
        (
            "Personalise a financial education lesson using the user's occupation, knowledge level, "
            "fears, goals, language, completed lessons, and (only with consent_given=True) income/expenses/"
            "savings via deterministic Python calculations. Returns all 11 lesson parts, interactive chart, "
            "and 7 chatbot UI components. Generated drafts are never marked as reviewed."
        ),
    ),
    "explain_financial_concept": (
        ExplainFinancialConceptToolArgs,
        (
            "Explain a financial concept simply for a first-time investor, grounded in starter lessons "
            "or FAQs and deterministic Python calculations (never inventing financial figures or "
            "guaranteeing returns)."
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


def get_education_tool_schemas() -> dict[str, dict[str, Any]]:
    """Return JSON schemas for all 3 education Gemini tools."""
    return {name: _clean_schema(model_cls) for name, (model_cls, _) in TOOL_SPECS.items()}


def get_education_tool_declarations() -> list[Any]:
    """Return google.genai.types.FunctionDeclaration objects for all 3 education tools."""
    from google.genai import types

    return [
        types.FunctionDeclaration(
            name=name,
            description=desc,
            parameters_json_schema=_clean_schema(model_cls),
        )
        for name, (model_cls, desc) in TOOL_SPECS.items()
    ]


def get_education_gemini_tool() -> Any:
    """Return a single google.genai.types.Tool bundling all 3 education declarations."""
    from google.genai import types

    return types.Tool(function_declarations=get_education_tool_declarations())


def execute_education_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any],
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    """Validate tool arguments with Pydantic and execute the requested education tool."""
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown education tool: '{tool_name}'.")

    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments)
    t0 = time.perf_counter()
    error_msg: str | None = None
    summary_key: str | None = None
    status = "completed"

    try:
        if tool_name == "get_financial_lesson":
            args = validated  # type: ignore[assignment]
            lesson = get_financial_lesson(
                args.lesson_id,  # type: ignore[attr-defined]
                preferred_language=args.preferred_language,  # type: ignore[attr-defined]
            )
            summary_key = lesson["lesson_id"]
            return {"feature": "financial_education", "lesson": lesson}

        if tool_name == "personalise_financial_lesson":
            args = validated  # type: ignore[assignment]
            req = PersonaliseLessonRequest(
                lesson_id=args.lesson_id,  # type: ignore[attr-defined]
                occupation=args.occupation,  # type: ignore[attr-defined]
                monthly_income=args.monthly_income,  # type: ignore[attr-defined]
                monthly_expenses=args.monthly_expenses,  # type: ignore[attr-defined]
                savings=args.savings,  # type: ignore[attr-defined]
                investment_experience=args.investment_experience,  # type: ignore[attr-defined]
                knowledge_level=args.knowledge_level,  # type: ignore[attr-defined]
                investment_fears=args.investment_fears,  # type: ignore[attr-defined]
                financial_goals=args.financial_goals,  # type: ignore[attr-defined]
                preferred_language=args.preferred_language,  # type: ignore[attr-defined]
                completed_lessons=args.completed_lessons,  # type: ignore[attr-defined]
                consent_given=args.consent_given,  # type: ignore[attr-defined]
                conversation_id=conversation_id,
            )
            resp = personalise_financial_lesson(
                req,
                authenticated_user_id=user_id,
                gemini_client=gemini_client,
            )
            summary_key = args.lesson_id  # type: ignore[attr-defined]
            return {
                "feature": resp.feature,
                "calculated_results": resp.calculated_results,
                "educational_explanation": resp.educational_explanation,
                "chart_data": resp.chart_data,
                "chatbot_components": resp.calculated_results.get("chatbot_components", []),
                "available_actions": resp.available_actions,
                "warnings": resp.warnings,
            }

        # explain_financial_concept
        args = validated  # type: ignore[assignment]
        req_exp = ExplainConceptRequest(
            concept=args.concept,  # type: ignore[attr-defined]
            lesson_id=args.lesson_id,  # type: ignore[attr-defined]
            occupation=args.occupation,  # type: ignore[attr-defined]
            monthly_income=args.monthly_income,  # type: ignore[attr-defined]
            knowledge_level=args.knowledge_level,  # type: ignore[attr-defined]
            preferred_language=args.preferred_language,  # type: ignore[attr-defined]
            consent_given=args.consent_given,  # type: ignore[attr-defined]
            conversation_id=conversation_id,
        )
        resp_exp = explain_financial_concept(
            req_exp,
            authenticated_user_id=user_id,
            gemini_client=gemini_client,
        )
        summary_key = resp_exp.calculated_results.get("matched_lesson_id") or args.concept  # type: ignore[attr-defined]
        return {
            "feature": resp_exp.feature,
            "calculated_results": resp_exp.calculated_results,
            "educational_explanation": resp_exp.educational_explanation,
            "chart_data": resp_exp.chart_data,
            "chatbot_components": resp_exp.calculated_results.get("chatbot_components", []),
            "available_actions": resp_exp.available_actions,
            "warnings": resp_exp.warnings,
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
                feature_type="financial_education",
                input_parameters=validated.model_dump(),
                output_result={"status": status, "target": summary_key},
                status=status,
                execution_time_ms=elapsed_ms,
                error_message=error_msg,
            )
