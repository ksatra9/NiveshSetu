"""Validated Gemini callable tools for Feature 12 — Multilingual AI Financial Companion."""

import time
import uuid
from typing import Any
from pydantic import BaseModel
from app.ai.gemini_client import GeminiClient
from app.ai.sarvam_client import SarvamClient
from app.database.repositories import ToolCallRepository
from app.schemas.multilingual import (
    DetectLanguageToolArgs,
    ProcessMultilingualToolArgs,
    TranslateFinancialTextToolArgs,
)
from app.services.multilingual.service import (
    detect_language,
    process_multilingual_message,
    translate_text,
)

TOOL_SPECS: dict[str, tuple[type[BaseModel], str]] = {
    "detect_language": (
        DetectLanguageToolArgs,
        "Detect user message language and script (English, Hindi, Marathi, or Hinglish) via Sarvam AI.",
    ),
    "translate_financial_text": (
        TranslateFinancialTextToolArgs,
        "Translate financial educational text while preserving terminology and numeric values.",
    ),
    "process_multilingual_message": (
        ProcessMultilingualToolArgs,
        "Detect, localise, and verify preservation of numbers and financial terms in a multilingual message.",
    ),
}


def _clean_schema(model_cls: type[BaseModel]) -> dict[str, Any]:
    raw = model_cls.model_json_schema()
    return {"type": "object", "properties": raw.get("properties", {}), "required": raw.get("required", [])}


def get_multilingual_tool_declarations() -> list[Any]:
    from google.genai import types

    return [
        types.FunctionDeclaration(name=name, description=desc, parameters_json_schema=_clean_schema(cls))
        for name, (cls, desc) in TOOL_SPECS.items()
    ]


def execute_multilingual_tool(
    tool_name: str,
    *,
    user_id: str,
    conversation_id: str | None = None,
    arguments: dict[str, Any] | None = None,
    sarvam_client: SarvamClient | None = None,
    gemini_client: GeminiClient | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    if tool_name not in TOOL_SPECS:
        raise ValueError(f"Unknown multilingual tool: '{tool_name}'.")
    model_cls, _ = TOOL_SPECS[tool_name]
    validated = model_cls.model_validate(arguments or {})
    t0 = time.perf_counter()
    status = "completed"
    error_msg: str | None = None
    try:
        args = validated.model_dump()
        if tool_name == "detect_language":
            return detect_language(args["text"], sarvam_client=sarvam_client).model_dump()
        if tool_name == "translate_financial_text":
            return translate_text(
                args["text"],
                source_language=args.get("source_language", "auto"),
                target_language=args.get("target_language", "hi"),
                sarvam_client=sarvam_client,
                gemini_client=gemini_client,
            ).model_dump()
        return process_multilingual_message(
            args["text"],
            target_language=args.get("target_language", "hinglish"),
            authenticated_user_id=user_id,
            conversation_id=conversation_id,
            sarvam_client=sarvam_client,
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
                feature_type="multilingual",
                input_parameters=validated.model_dump(),
                output_result={"status": status},
                status=status,
                execution_time_ms=int((time.perf_counter() - t0) * 1000),
                error_message=error_msg,
            )
