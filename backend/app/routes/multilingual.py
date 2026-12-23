"""API routes for Feature 12 — Multilingual AI Financial Companion."""

from typing import Optional
from typing import Literal
import re
from concurrent.futures import ThreadPoolExecutor
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, File, Form, UploadFile
from app.database.auth import AuthenticatedUser, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.multilingual import (
    DetectLanguageRequest,
    ProcessMultilingualRequest,
    SpeakRequest,
    TranslateRequest,
)
from app.services.multilingual.service import (
    detect_language,
    get_supported_languages,
    process_multilingual_message,
    speech_to_text,
    text_to_speech,
    translate_text,
)

router = APIRouter(prefix="/api/language", tags=["Multilingual Companion"])

UILanguage = Literal["hi", "hinglish", "mr", "gu", "ta", "bn", "te", "kn", "ml", "pa", "od"]

class UITranslation(BaseModel):
    language: UILanguage
    texts: list[str] = Field(min_length=1, max_length=20)

@router.post("/ui")
def translate_ui(payload: UITranslation):
    """Translate application copy using Mayura. Return an explicit offline result if unavailable."""
    from app.ai.sarvam_client import get_sarvam_client
    client = get_sarvam_client()
    if not client.is_live:
        return {"available": False, "texts": []}
    if any(not t.strip() or len(t) > 700 for t in payload.texts):
        return {"available": False, "texts": []}
    target = "hi" if payload.language == "hinglish" else payload.language
    separator = "\n|||NVS|||\n"
    groups, group = [], []
    for text in payload.texts:
        if group and len(separator.join([*group, text])) > 900:
            groups.append(group)
            group = []
        group.append(text)
    if group:
        groups.append(group)
    out = []
    try:
        for group in groups:
            result = client.translate(
                separator.join(group), source_language_code="en-IN",
                target_language_code=target + "-IN",
                mode="code-mixed" if payload.language == "hinglish" else "modern-colloquial",
                output_script="roman" if payload.language == "hinglish" else None,
            )
            parts = re.split(r"\s*\|\|\|NVS\|\|\|\s*", result.get("translated_text", ""))
            if result.get("mode") != "live":
                return {"available": False, "texts": []}
            if len(parts) != len(group):
                def single(text):
                    return client.translate(
                        text, source_language_code="en-IN",
                        target_language_code=target + "-IN",
                        mode="code-mixed" if payload.language == "hinglish" else "modern-colloquial",
                        output_script="roman" if payload.language == "hinglish" else None,
                    )
                with ThreadPoolExecutor(max_workers=4) as pool:
                    singles = list(pool.map(single, group))
                if any(item.get("mode") != "live" for item in singles):
                    return {"available": False, "texts": []}
                parts = [item.get("translated_text", "") for item in singles]
            out.extend(p.strip() for p in parts)
    except Exception:
        return {"available": False, "texts": []}
    return {"available": True, "texts": out}


@router.get("/supported", response_model=FeatureResponse, summary="List supported languages and configured Sarvam models")
def supported_languages_endpoint() -> FeatureResponse:
    return get_supported_languages()


@router.post("/detect", response_model=FeatureResponse, summary="Detect language and script (English, Hindi, Marathi, Hinglish)")
def detect_language_endpoint(payload: DetectLanguageRequest) -> FeatureResponse:
    return detect_language(payload.text)


@router.post("/translate", response_model=FeatureResponse, summary="Translate financial text while preserving terminology and numbers")
def translate_endpoint(payload: TranslateRequest) -> FeatureResponse:
    return translate_text(
        payload.text,
        source_language=payload.source_language,
        target_language=payload.target_language,
        mode=payload.mode,
    )


@router.post("/transcribe", response_model=FeatureResponse, summary="Transcribe voice question via Sarvam AI STT")
async def transcribe_endpoint(
    file: UploadFile = File(...),
    language: str = Form(default="auto"),
    mode: str = Form(default="transcribe"),
    conversation_id: Optional[str] = Form(default=None),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    audio_bytes = await file.read(5000001)
    if len(audio_bytes)>5000000:
        from fastapi import HTTPException
        raise HTTPException(413, "Audio too large.")
    return speech_to_text(
        audio_bytes,
        filename=file.filename or "audio.wav",
        content_type=file.content_type or "audio/wav",
        language=language,
        mode=mode,
        authenticated_user_id=user.user_id if user else None,
        conversation_id=conversation_id,
    )


@router.post("/speak", response_model=FeatureResponse, summary="Synthesise speech via Sarvam AI TTS")
def speak_endpoint(
    payload: SpeakRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return text_to_speech(
        payload.text,
        language=payload.language,
        speaker=payload.speaker,
        pace=payload.pace,
        speech_sample_rate=payload.speech_sample_rate,
        authenticated_user_id=user.user_id if user else None,
        conversation_id=payload.conversation_id,
        save_to_storage=payload.save_to_storage,
    )


@router.post("/process", response_model=FeatureResponse, summary="Process multilingual message with value preservation")
def process_message_endpoint(
    payload: ProcessMultilingualRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return process_multilingual_message(
        payload.text,
        target_language=payload.target_language,
        authenticated_user_id=user.user_id if user else None,
        conversation_id=payload.conversation_id,
    )
