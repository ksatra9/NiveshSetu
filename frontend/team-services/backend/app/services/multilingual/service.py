"""Feature 12 — Multilingual AI Financial Companion (Sarvam AI + Gemini Hinglish + Storage)."""

import base64
import re
from typing import Any
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.ai.sarvam_client import SarvamClient, get_sarvam_client
from app.config import get_settings
from app.core.exceptions import InvalidInputError
from app.core.safety_rules import check_no_sensitive_credentials
from app.database.repositories import ConversationRepository, MessageRepository, ProfileRepository
from app.database.storage import StorageService
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response

MULTILINGUAL_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's multilingual financial educator. "
    "Preserve ALL financial terms (SIP, Mutual funds, FD, EMI, Inflation, Compounding, "
    "Emergency fund, Risk, Return, Diversification, Liquidity) and NEVER alter currency "
    "amounts, percentages, dates, or financial warnings."
)

ALLOWED_AUDIO_MIME_TYPES = {
    "audio/wav", "audio/x-wav", "audio/wave", "audio/mpeg", "audio/mp3",
    "audio/webm", "audio/ogg", "audio/mp4", "audio/aac", "application/octet-stream",
}

SUPPORTED_LANGUAGES = [
    {"code": "en", "bcp47": "en-IN", "name": "English", "native_name": "English"},
    {"code": "hi", "bcp47": "hi-IN", "name": "Hindi", "native_name": "हिन्दी"},
    {"code": "mr", "bcp47": "mr-IN", "name": "Marathi", "native_name": "मराठी"},
    {"code": "hinglish", "bcp47": "hi-IN", "name": "Hinglish", "native_name": "Hinglish (Roman Hindi)"},
]

_FRIENDLY_TO_BCP47 = {
    "auto": "auto", "en": "en-IN", "en-in": "en-IN", "english": "en-IN",
    "hi": "hi-IN", "hi-in": "hi-IN", "hindi": "hi-IN",
    "mr": "mr-IN", "mr-in": "mr-IN", "marathi": "mr-IN",
    "hinglish": "hi-IN",
}

_BCP47_TO_FRIENDLY = {"en-IN": "en", "hi-IN": "hi", "mr-IN": "mr"}

_PRESERVED_FIN_TERMS = [
    "SIP", "Mutual funds", "mutual fund", "FD", "EMI", "OTP", "UPI PIN",
    "inflation", "compounding", "emergency fund", "risk", "return",
    "diversification", "liquidity",
]

_NUMBER_RE = re.compile(r"(?:₹|INR|Rs\.?)?\s*\d[\d,]*(?:\.\d+)?%?")


def _normalize_lang(code: str) -> str:
    return _FRIENDLY_TO_BCP47.get(code.strip().lower(), "en-IN")


def _build_multilingual_components(
    *,
    selected_language: str = "en",
    transcript: str | None = None,
    audio_url: str | None = None,
    status: str = "ready",
    error_fallback: str | None = None,
) -> list[dict[str, Any]]:
    return validate_safe_components([
        {"type": "language_selector", "selected": selected_language, "languages": SUPPORTED_LANGUAGES},
        {"type": "microphone_button", "enabled": True, "supported_formats": ["wav", "mp3", "webm", "ogg", "m4a"]},
        {"type": "recording_indicator", "status": status},
        {"type": "transcription_preview", "transcript": transcript},
        {"type": "audio_playback_button", "audio_url": audio_url, "available": bool(audio_url)},
        {"type": "speech_processing_status", "status": status},
        {"type": "voice_error_fallback", "fallback_text": error_fallback, "text_only_mode": bool(error_fallback)},
    ])


def get_supported_languages() -> FeatureResponse:
    settings = get_settings()
    components = _build_multilingual_components()
    return build_response(
        feature="multilingual",
        input_assumptions={},
        calculated_results={
            "languages": SUPPORTED_LANGUAGES,
            "total_languages": len(SUPPORTED_LANGUAGES),
            "configured_models": {
                "stt": settings.SARVAM_STT_MODEL,
                "tts": settings.SARVAM_TTS_MODEL,
                "translation": settings.SARVAM_TRANSLATION_MODEL,
            },
            "voice_retention_enabled": settings.VOICE_RETENTION_ENABLED,
            "chatbot_components": components,
        },
        educational_explanation="NiveshSetu AI supports English, Hindi, Marathi, and Hinglish text and voice workflows.",
        components=components,
        is_simulation=False,
    )


def preserve_financial_values(source_text: str, translated_text: str) -> dict[str, Any]:
    """Verify numerical amounts, percentages, and core financial terms survive translation intact."""
    def _extract_nums(txt: str) -> list[str]:
        return [re.sub(r"[^\d.%]", "", m) for m in _NUMBER_RE.findall(txt) if any(ch.isdigit() for ch in m)]

    src_nums = _extract_nums(source_text)
    tgt_nums = set(_extract_nums(translated_text))
    missing_nums = [n for n in src_nums if n not in tgt_nums]
    preserved_terms = [t for t in _PRESERVED_FIN_TERMS if re.search(rf"\b{re.escape(t)}\b", source_text, re.IGNORECASE)]
    return {
        "source_values": src_nums,
        "missing_values": missing_nums,
        "values_preserved": len(missing_nums) == 0,
        "preserved_financial_terms": preserved_terms,
    }


def detect_language(text: str, sarvam_client: SarvamClient | None = None) -> FeatureResponse:
    check_no_sensitive_credentials(text)
    client = sarvam_client or get_sarvam_client()
    raw = client.detect_language(text)
    bcp = raw.get("language_code") or "en-IN"
    script = raw.get("script_code") or "Latn"
    is_hinglish = (bcp == "hi-IN" and script == "Latn")
    friendly = "hinglish" if is_hinglish else _BCP47_TO_FRIENDLY.get(bcp, "en")
    components = _build_multilingual_components(selected_language=friendly)

    return build_response(
        feature="multilingual",
        input_assumptions={"text_length": len(text)},
        calculated_results={
            "detected_language": friendly,
            "language_code": bcp,
            "script_code": script,
            "is_hinglish": is_hinglish,
            "request_id": raw.get("request_id"),
            "provider_mode": raw.get("mode", "demo_fallback"),
            "chatbot_components": components,
        },
        educational_explanation=f"Detected language as '{friendly}' ({bcp}, script {script}).",
        components=components,
        warnings=(
            ["Using demo language detection fallback (live Sarvam API key not active)."]
            if raw.get("mode") != "live"
            else []
        ),
        is_simulation=False,
    )


def translate_text(
    text: str,
    *,
    source_language: str = "auto",
    target_language: str = "hi",
    mode: str = "modern-colloquial",
    sarvam_client: SarvamClient | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    check_no_sensitive_credentials(text)
    src_bcp = _normalize_lang(source_language)
    tgt_low = target_language.strip().lower()
    tgt_bcp = _normalize_lang(tgt_low)

    s_client = sarvam_client or get_sarvam_client()
    g_client = gemini_client or get_gemini_client()

    if tgt_low == "hinglish":
        preserved = [t for t in _PRESERVED_FIN_TERMS if re.search(rf"\b{re.escape(t)}\b", text, re.IGNORECASE)]
        fallback_hinglish = f"Samjhiye aasan bhasha mein: {text}"
        prompt = (
            "Rewrite the following financial education message into friendly, natural Hinglish "
            "(Hindi in Roman script mixed with English). "
            f"MUST preserve these financial terms verbatim: {preserved or _PRESERVED_FIN_TERMS}. "
            "Do NOT alter any numbers, amounts, percentages, dates, or warnings.\n"
            f"Text: {text}"
        )
        translated, used_live = g_client.generate_explanation(
            prompt,
            fallback_text=fallback_hinglish,
            system_instruction=MULTILINGUAL_SYSTEM_INSTRUCTION,
        )
        check = preserve_financial_values(text, translated)
        provider_mode = "live_gemini_hinglish" if used_live else "demo_fallback"
        return build_response(
            feature="multilingual",
            input_assumptions={"source_language": source_language, "target_language": "hinglish", "preserved_terms": preserved},
            calculated_results={
                "translated_text": translated,
                "source_language_code": src_bcp,
                "target_language_code": "hi-IN",
                "style": "code-mixed-hinglish",
                "preserved_financial_terms": preserved,
                "value_preservation_check": check,
                "provider_mode": provider_mode,
            },
            educational_explanation="Converted to Hinglish while preserving core financial terminology and values.",
            warnings=([] if used_live else ["Using demo Hinglish fallback (live Gemini API not active)."]),
            is_simulation=False,
        )

    effective_mode = mode
    res = s_client.translate(text, source_language_code=src_bcp, target_language_code=tgt_bcp, mode=effective_mode)
    translated_out = res.get("translated_text", "")
    check = preserve_financial_values(text, translated_out)
    warnings = ["Using demo translation fallback (live Sarvam API key not active)."] if res.get("mode") != "live" else []
    if not check["values_preserved"]:
        warnings.append(f"Review numeric preservation in translation: missing {check['missing_values']}.")

    return build_response(
        feature="multilingual",
        input_assumptions={"source_language": source_language, "target_language": target_language, "mode": effective_mode},
        calculated_results={
            "translated_text": translated_out,
            "source_language_code": res.get("source_language_code", src_bcp),
            "target_language_code": tgt_bcp,
            "model": res.get("model"),
            "request_id": res.get("request_id"),
            "value_preservation_check": check,
            "provider_mode": res.get("mode", "demo_fallback"),
        },
        educational_explanation=f"Translated text to '{target_language}' ({tgt_bcp}).",
        warnings=warnings,
        is_simulation=False,
    )


def speech_to_text(
    audio_bytes: bytes,
    filename: str = "audio.wav",
    content_type: str = "audio/wav",
    *,
    language: str = "auto",
    mode: str = "transcribe",
    sarvam_client: SarvamClient | None = None,
    authenticated_user_id: str | None = None,
    conversation_id: str | None = None,
) -> FeatureResponse:
    ct = (content_type or "audio/wav").lower().split(";")[0].strip()
    if ct not in ALLOWED_AUDIO_MIME_TYPES:
        raise InvalidInputError(f"Unsupported audio format '{ct}'. Allowed: wav, mp3, webm, ogg, mp4, aac.")

    settings = get_settings()
    client = sarvam_client or get_sarvam_client()
    lang_bcp = _normalize_lang(language)
    eff_mode = "codemix" if language.lower() == "hinglish" and mode == "transcribe" else mode

    stored_path = None
    if authenticated_user_id and conversation_id and settings.VOICE_RETENTION_ENABLED:
        ConversationRepository().get_owned(conversation_id, authenticated_user_id)
        up = StorageService().upload_bytes(
            bucket="voice-recordings",
            user_id=authenticated_user_id,
            conversation_id=conversation_id,
            filename=filename,
            content_type=ct if ct != "application/octet-stream" else "audio/wav",
            data=audio_bytes,
        )
        stored_path = up["path"]

    try:
        res = client.speech_to_text(
            audio_bytes,
            filename=filename,
            content_type=ct,
            language_code=lang_bcp,
            mode=eff_mode,
        )
        transcript = (res.get("transcript") or "").strip()
        warnings = ["Using demo STT fallback (live Sarvam API key not active)."] if res.get("mode") != "live" else []
        if not transcript:
            warnings.append("Empty transcription received; please retry speaking clearly or type your question.")
        components = _build_multilingual_components(
            selected_language=language if language in ("en", "hi", "mr", "hinglish") else "hi",
            transcript=transcript,
            status="completed" if transcript else "empty",
            error_fallback=None if transcript else "No speech detected. You can type your question instead.",
        )
        return build_response(
            feature="multilingual",
            input_assumptions={"filename": filename, "content_type": ct, "language": language, "mode": eff_mode, "audio_bytes": len(audio_bytes)},
            calculated_results={
                "transcript": transcript,
                "language_code": res.get("language_code"),
                "model": res.get("model"),
                "output_mode": res.get("output_mode"),
                "request_id": res.get("request_id"),
                "audio_storage_path": stored_path,
                "voice_retention_enabled": settings.VOICE_RETENTION_ENABLED,
                "provider_mode": res.get("mode", "demo_fallback"),
                "chatbot_components": components,
            },
            educational_explanation="Audio transcribed via Sarvam AI speech-to-text integration.",
            components=components,
            warnings=warnings,
            is_simulation=False,
        )
    except Exception as exc:
        components = _build_multilingual_components(
            selected_language=language if language in ("en", "hi", "mr", "hinglish") else "hi",
            status="error",
            error_fallback="Voice transcription unavailable. Please continue in text mode.",
        )
        return build_response(
            feature="multilingual",
            status="partial",
            input_assumptions={"filename": filename, "language": language},
            calculated_results={"transcript": "", "provider_mode": "error_fallback", "chatbot_components": components},
            educational_explanation="Speech-to-text failed; text-only fallback enabled.",
            components=components,
            warnings=[f"STT fallback active: {exc}"],
            is_simulation=False,
        )


transcribe_audio = speech_to_text


def text_to_speech(
    text: str,
    *,
    language: str = "hi",
    speaker: str | None = None,
    pace: float = 1.0,
    speech_sample_rate: int = 22050,
    sarvam_client: SarvamClient | None = None,
    authenticated_user_id: str | None = None,
    conversation_id: str | None = None,
    save_to_storage: bool = False,
) -> FeatureResponse:
    check_no_sensitive_credentials(text)
    client = sarvam_client or get_sarvam_client()
    lang_bcp = _normalize_lang(language)

    try:
        res = client.text_to_speech(
            text, target_language_code=lang_bcp, speaker=speaker, pace=pace, speech_sample_rate=speech_sample_rate
        )
        audios = res.get("audios", [])
        signed_url = None
        stored_path = None
        if save_to_storage and authenticated_user_id and conversation_id and audios:
            ConversationRepository().get_owned(conversation_id, authenticated_user_id)
            storage = StorageService()
            meta = storage.upload_bytes(
                bucket="generated-audio",
                user_id=authenticated_user_id,
                conversation_id=conversation_id,
                filename="reply.wav",
                content_type="audio/wav",
                data=base64.b64decode(audios[0]),
            )
            stored_path = meta["path"]
            signed_url = storage.create_signed_url(bucket="generated-audio", path=stored_path, actor_id=authenticated_user_id)

        components = _build_multilingual_components(
            selected_language=language if language in ("en", "hi", "mr", "hinglish") else "hi",
            audio_url=signed_url,
            status="completed",
        )
        return build_response(
            feature="multilingual",
            input_assumptions={"language": language, "target_language_code": lang_bcp, "pace": pace, "speech_sample_rate": speech_sample_rate},
            calculated_results={
                "audios": audios,
                "audio_format": res.get("audio_format", "wav_base64"),
                "audio_storage_path": stored_path,
                "signed_audio_url": signed_url,
                "model": res.get("model"),
                "speaker": res.get("speaker"),
                "request_id": res.get("request_id"),
                "provider_mode": res.get("mode", "demo_fallback"),
                "chatbot_components": components,
            },
            educational_explanation="Audio synthesis completed via Sarvam AI text-to-speech integration.",
            components=components,
            warnings=(
                ["Using demo silent WAV fallback (live Sarvam API key not active)."]
                if res.get("mode") != "live"
                else []
            ),
            is_simulation=False,
        )
    except Exception as exc:
        components = _build_multilingual_components(
            selected_language=language if language in ("en", "hi", "mr", "hinglish") else "hi",
            status="error",
            error_fallback="Audio playback unavailable; displaying text response instead.",
        )
        return build_response(
            feature="multilingual",
            status="partial",
            input_assumptions={"language": language},
            calculated_results={"audios": [], "provider_mode": "error_fallback", "chatbot_components": components},
            educational_explanation="Speech generation failed; text-only fallback enabled.",
            components=components,
            warnings=[f"TTS fallback active: {exc}"],
            is_simulation=False,
        )


generate_speech = text_to_speech


def localise_financial_response(
    response_payload: FeatureResponse | dict[str, Any],
    target_language: str,
    *,
    sarvam_client: SarvamClient | None = None,
    gemini_client: GeminiClient | None = None,
) -> dict[str, Any]:
    data = response_payload.model_dump() if isinstance(response_payload, FeatureResponse) else dict(response_payload)
    if target_language.strip().lower() == "en":
        return data

    explanation = data.get("educational_explanation", "")
    if explanation:
        t_res = translate_text(
            explanation, source_language="en", target_language=target_language,
            sarvam_client=sarvam_client, gemini_client=gemini_client,
        )
        data["educational_explanation"] = t_res.calculated_results["translated_text"]
        data["message"] = data["educational_explanation"]

    loc_warnings = []
    for w in data.get("warnings", []):
        tw = translate_text(
            w, source_language="en", target_language=target_language,
            sarvam_client=sarvam_client, gemini_client=gemini_client,
        )
        loc_warnings.append(tw.calculated_results["translated_text"])
    data["warnings"] = loc_warnings
    return data


def process_multilingual_message(
    text: str,
    *,
    target_language: str = "hinglish",
    authenticated_user_id: str | None = None,
    conversation_id: str | None = None,
    sarvam_client: SarvamClient | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    """Full multilingual text workflow: detect -> translate/localise -> preserve values -> optional persist."""
    check_no_sensitive_credentials(text)
    lid_res = detect_language(text, sarvam_client=sarvam_client)
    detected = lid_res.calculated_results["detected_language"]
    tr_res = translate_text(
        text, source_language=detected, target_language=target_language,
        sarvam_client=sarvam_client, gemini_client=gemini_client,
    )
    translated = tr_res.calculated_results["translated_text"]

    if authenticated_user_id:
        ProfileRepository().upsert_profile(authenticated_user_id, {"preferred_language": target_language})
        if conversation_id:
            ConversationRepository().get_owned(conversation_id, authenticated_user_id)
            MessageRepository().append_atomic(
                conversation_id=conversation_id,
                role="user",
                content=text,
                language=detected,
                original_text=text,
                translated_text=translated,
                message_type="text",
            )

    components = _build_multilingual_components(selected_language=target_language, status="completed")
    return build_response(
        feature="multilingual",
        input_assumptions={"target_language": target_language, "detected_language": detected},
        calculated_results={
            "detected_language": detected,
            "original_text": text,
            "translated_text": translated,
            "value_preservation_check": tr_res.calculated_results.get("value_preservation_check"),
            "chatbot_components": components,
        },
        educational_explanation=translated,
        components=components,
        warnings=tr_res.warnings,
        is_simulation=False,
    )
