"""Sarvam AI multilingual text and voice pipeline for the central NiveshSetu AI Agent.

Supported languages: English (en), Hindi (hi), Marathi (mr), Hinglish (hinglish).
Avoids unnecessary translation calls on text messages because Gemini understands
the original language natively; preserves all currency values, percentages,
dates, financial terminology, and disclaimers.
"""

from dataclasses import dataclass, field
import re
from typing import Any
from app.ai.sarvam_client import SarvamClient, get_sarvam_client
from app.services.multilingual.service import (
    ALLOWED_AUDIO_MIME_TYPES,
    SUPPORTED_LANGUAGES,
    preserve_financial_values,
)

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_MARATHI_WORDS = {"आहे", "माझे", "तुम्ही", "बचत", "गुंतवणूक", "पैसे", "कसे", "नाही", "मला", "पाहिजे", "भीती"}
_HINGLISH_WORDS = {
    "mera", "meri", "mere", "mujhe", "paisa", "paise", "lagane", "darr", "dar", "lagta",
    "hai", "nahi", "kya", "kaise", "bachat", "nivesh", "samajh", "karna", "chahiye", "mein", "se",
}

_LANG_TO_BCP47 = {lang: lang + "-IN" for lang in ("en", "hi", "mr", "gu", "ta", "bn", "te", "kn", "ml", "pa", "od")}
_LANG_TO_BCP47["hinglish"] = "hi-IN"


@dataclass
class LanguageInputContext:
    original_text: str
    detected_language: str
    effective_language: str
    translation_skipped: bool = True
    warnings: list[str] = field(default_factory=list)


@dataclass
class LocalisedOutput:
    text: str
    language: str
    translated_text: str | None = None
    preservation_report: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass
class VoiceTranscriptResult:
    transcript: str
    language: str
    provider_mode: str
    ok: bool = True
    warnings: list[str] = field(default_factory=list)


@dataclass
class VoiceAudioResult:
    audio_bytes: bytes | None
    content_type: str = "audio/wav"
    provider_mode: str = "text_only_fallback"
    warnings: list[str] = field(default_factory=list)


class LanguagePipeline:
    """Orchestrates language detection, selective translation, STT, and TTS with safe fallbacks."""

    def __init__(self, sarvam_client: SarvamClient | None = None) -> None:
        self._sarvam = sarvam_client

    @property
    def sarvam(self) -> SarvamClient:
        return self._sarvam or get_sarvam_client()

    @staticmethod
    def _heuristic_detect(text: str) -> str:
        if _DEVANAGARI_RE.search(text):
            tokens = set(re.findall(r"[\u0900-\u097F]+", text))
            if tokens & _MARATHI_WORDS:
                return "mr"
            return "hi"
        words = set(re.findall(r"[a-zA-Z]+", text.lower()))
        if len(words & _HINGLISH_WORDS) >= 2:
            return "hinglish"
        return "en"

    def prepare_text_input(self, text: str, requested_language: str | None = "en") -> LanguageInputContext:
        """Identify input language while skipping unnecessary Sarvam translation calls."""
        req = (requested_language or "en").strip().lower()
        detected = self._heuristic_detect(text)
        warnings: list[str] = []

        if req == "auto":
            try:
                if self.sarvam.is_live:
                    raw = self.sarvam.detect_language(text)
                    bcp = raw.get("language_code") or "en-IN"
                    if bcp == "mr-IN":
                        detected = "mr"
                    elif bcp == "hi-IN":
                        detected = "hi" if _DEVANAGARI_RE.search(text) else "hinglish"
                    else:
                        detected = "en"
            except Exception:
                warnings.append("Language auto-detection fell back to local detection.")
            effective = detected
        elif req in _LANG_TO_BCP47:
            # Honor the explicit UI locale for scripts that cannot be inferred locally.
            # For English/Hindi/Hinglish, the user's actual message language wins.
            if req in ("en", "hi", "hinglish") and detected in ("en", "hi", "hinglish"):
                effective = detected
            else:
                effective = req
        else:
            effective = detected
            warnings.append(f"Unsupported language '{requested_language}'; defaulted to '{effective}'.")

        return LanguageInputContext(
            original_text=text,
            detected_language=detected,
            effective_language=effective,
            translation_skipped=True,  # Gemini reads en/hi/mr/hinglish directly without redundant translation
            warnings=warnings,
        )

    def localise_output(
        self,
        text: str,
        *,
        target_language: str,
        source_language: str = "en",
    ) -> LocalisedOutput:
        """Translate only when needed (hi/mr from English), preserving all financial values and terms."""
        warnings: list[str] = []
        if target_language == "en":
            return LocalisedOutput(
                text=text,
                language=target_language,
                translated_text=None,
                preservation_report=preserve_financial_values(text, text),
                warnings=warnings,
            )

        from app.ai.offline_translations import SIP_REPLY, SIP_TRANSLATIONS
        normalized = " ".join(text.split())
        sip_body = SIP_REPLY.split("\n", 1)[0]
        if target_language in SIP_TRANSLATIONS and normalized in (" ".join(SIP_REPLY.split()), sip_body):
            translated = SIP_TRANSLATIONS[target_language]
            return LocalisedOutput(
                text=translated, language=target_language, translated_text=translated,
                preservation_report=preserve_financial_values(text, translated),
            )

        if target_language in _LANG_TO_BCP47 and target_language != "en":
            try:
                raw = self.sarvam.translate(
                    text,
                    source_language_code=_LANG_TO_BCP47.get(source_language, "en-IN"),
                    target_language_code=_LANG_TO_BCP47[target_language],
                    mode="code-mixed" if target_language == "hinglish" else "modern-colloquial",
                    output_script="roman" if target_language == "hinglish" else None,
                )
                candidate = (raw.get("translated_text") or "").strip()
                if not candidate or raw.get("mode") != "live":
                    raise ValueError("Empty translation returned.")
                report = preserve_financial_values(text, candidate)
                if not report.get("values_preserved", True):
                    warnings.append(
                        "Translation omitted some numerical values; showing original text to keep calculations exact."
                    )
                    return LocalisedOutput(
                        text=text,
                        language=target_language,
                        translated_text=None,
                        preservation_report=report,
                        warnings=warnings,
                    )
                return LocalisedOutput(
                    text=candidate,
                    language=target_language,
                    translated_text=candidate,
                    preservation_report=report,
                    warnings=warnings,
                )
            except Exception:
                warnings.append("Sarvam translation unavailable; text-only fallback returned in original language.")
                return LocalisedOutput(
                    text=text,
                    language=target_language,
                    translated_text=None,
                    preservation_report=preserve_financial_values(text, text),
                    warnings=warnings,
                )

        return LocalisedOutput(text=text, language=target_language, warnings=warnings)

    def transcribe_voice(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "voice.wav",
        content_type: str = "audio/wav",
        language: str = "hi",
    ) -> VoiceTranscriptResult:
        """Transcribe uploaded audio via Sarvam STT with text-only fallback."""
        if not audio_bytes:
            return VoiceTranscriptResult(
                transcript="",
                language=language,
                provider_mode="text_only_fallback",
                ok=False,
                warnings=["Uploaded audio was empty. Please record again or type your question."],
            )
        if content_type not in ALLOWED_AUDIO_MIME_TYPES:
            return VoiceTranscriptResult(
                transcript="",
                language=language,
                provider_mode="text_only_fallback",
                ok=False,
                warnings=[f"Unsupported audio format '{content_type}'. Please use wav/mp3/webm/ogg/m4a or type text."],
            )
        try:
            res = self.sarvam.speech_to_text(
                audio_bytes,
                filename=filename,
                content_type=content_type,
                language_code=_LANG_TO_BCP47.get(language, "hi-IN"),
                mode="codemix" if language == "hinglish" else "transcribe",
            )
            transcript = (res.get("transcript") or "").strip()
            if not transcript:
                return VoiceTranscriptResult(
                    transcript="",
                    language=language,
                    provider_mode=res.get("mode", "demo_fallback"),
                    ok=False,
                    warnings=["Could not detect clear speech. Please retry or type your message."],
                )
            return VoiceTranscriptResult(
                transcript=transcript,
                language=language,
                provider_mode=res.get("mode", "demo_fallback"),
                ok=True,
                warnings=[],
            )
        except Exception:
            return VoiceTranscriptResult(
                transcript="",
                language=language,
                provider_mode="text_only_fallback",
                ok=False,
                warnings=["Speech-to-text service is temporarily unavailable; please type your question in text."],
            )

    def synthesise_voice(self, text: str, *, language: str = "hi") -> VoiceAudioResult:
        """Generate TTS audio via Sarvam with silent fallback to text-only mode on failure."""
        import base64

        try:
            res = self.sarvam.text_to_speech(
                (text or "")[:800],
                target_language_code=_LANG_TO_BCP47.get(language, "hi-IN"),
            )
            audio_b64 = (res.get("audios") or [None])[0]
            if not audio_b64:
                return VoiceAudioResult(
                    audio_bytes=None,
                    provider_mode="text_only_fallback",
                    warnings=["Voice audio could not be generated; showing text response."],
                )
            return VoiceAudioResult(
                audio_bytes=base64.b64decode(audio_b64),
                content_type="audio/wav",
                provider_mode=res.get("mode", "demo_fallback"),
            )
        except Exception:
            return VoiceAudioResult(
                audio_bytes=None,
                provider_mode="text_only_fallback",
                warnings=["Text-to-speech service is temporarily unavailable; text response delivered instead."],
            )

    @staticmethod
    def supported_languages() -> list[dict[str, str]]:
        return list(SUPPORTED_LANGUAGES)
