"""Sarvam AI REST API client using httpx against verified official endpoints.

Verified Sarvam AI endpoints (https://docs.sarvam.ai):
- Language Detection: POST https://api.sarvam.ai/text-lid
- Translation:        POST https://api.sarvam.ai/translate
- Speech-to-Text:     POST https://api.sarvam.ai/speech-to-text (multipart/form-data)
- Text-to-Speech:     POST https://api.sarvam.ai/text-to-speech

Auth header: api-subscription-key: <SARVAM_API_KEY>
"""

import base64
import logging
import re
from typing import Any
import httpx
from app.config import get_settings
from app.core.exceptions import ExternalAIServiceError

logger = logging.getLogger(__name__)

# Minimal valid silent WAV bytes (44-byte header + 160 bytes silence) for deterministic demo mode TTS
_DEMO_SILENT_WAV_B64 = base64.b64encode(
    b"RIFF\xc4\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00"
    b"\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00data\xa0\x00\x00\x00" + b"\x00" * 160
).decode("ascii")

_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_MARATHI_MARKERS = {"आहे", "माझे", "तुम्ही", "बचत", "गुंतवणूक", "पैसे", "कसे", "नाही", "मला", "पाहिजे"}
_HINGLISH_MARKERS = {
    "mera", "meri", "mere", "paisa", "paise", "kaise", "kya", "hai", "nahi",
    "bachat", "nivesh", "samajh", "darr", "dar", "karna", "karu", "chahiye", "zyada",
}


class SarvamClient:
    """Async/sync-friendly httpx wrapper for Sarvam AI APIs with demo-mode fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        stt_model: str | None = None,
        tts_model: str | None = None,
        translation_model: str | None = None,
        demo_mode: bool | None = None,
        timeout: float = 20.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = settings.SARVAM_API_KEY if api_key is None else api_key
        self.base_url = (settings.SARVAM_BASE_URL if base_url is None else base_url).rstrip("/")
        self.stt_model = settings.SARVAM_STT_MODEL if stt_model is None else stt_model
        self.tts_model = settings.SARVAM_TTS_MODEL if tts_model is None else tts_model
        self.translation_model = (
            settings.SARVAM_TRANSLATION_MODEL if translation_model is None else translation_model
        )
        self.demo_mode = (settings.DEMO_MODE and not settings.LIVE_AI) if demo_mode is None else demo_mode
        self.timeout = timeout
        self._http_client = http_client

    @property
    def is_live(self) -> bool:
        """True only when a Sarvam API key is configured and demo mode is disabled."""
        return bool(self.api_key) and not self.demo_mode

    def _headers(self, *, json_content: bool = True) -> dict[str, str]:
        headers = {"api-subscription-key": self.api_key}
        if json_content:
            headers["Content-Type"] = "application/json"
        return headers

    def _post_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if self._http_client is not None:
            resp = self._http_client.post(url, json=payload, headers=self._headers(), timeout=self.timeout)
        else:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, json=payload, headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def _post_multipart(
        self,
        path: str,
        files: dict[str, Any],
        data: dict[str, Any],
    ) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        if self._http_client is not None:
            resp = self._http_client.post(
                url,
                files=files,
                data=data,
                headers=self._headers(json_content=False),
                timeout=self.timeout,
            )
        else:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    url,
                    files=files,
                    data=data,
                    headers=self._headers(json_content=False),
                )
        resp.raise_for_status()
        return resp.json()

    def _default_tts_speaker(self) -> str:
        if self.tts_model == "bulbul:v4-flash":
            return "ishita_enhi_companion"
        return "shubh"

    def detect_language(self, text: str) -> dict[str, Any]:
        """Call POST /text-lid (max 1,000 characters)."""
        trimmed = text[:1000]
        if not self.is_live:
            return self._demo_detect_language(trimmed)

        try:
            data = self._post_json("/text-lid", {"input": trimmed})
            data["mode"] = "live"
            return data
        except Exception as exc:
            logger.warning("Sarvam /text-lid failed: %s", exc)
            if self.demo_mode:
                return self._demo_detect_language(trimmed)
            raise ExternalAIServiceError(f"Sarvam language detection failed: {type(exc).__name__}") from exc

    def translate(
        self,
        text: str,
        *,
        source_language_code: str = "auto",
        target_language_code: str = "hi-IN",
        mode: str = "modern-colloquial",
        output_script: str | None = None,
    ) -> dict[str, Any]:
        """Call POST /translate with chunking respecting model limits."""
        max_len = 1000 if self.translation_model == "mayura:v1" else 2000
        if not self.is_live:
            return self._demo_translate(text, source_language_code, target_language_code, mode)

        chunks = [text[i : i + max_len] for i in range(0, max(len(text), 1), max_len)]
        translated_parts: list[str] = []
        last_request_id = None
        detected_source = source_language_code

        try:
            for chunk in chunks:
                payload: dict[str, Any] = {
                    "input": chunk,
                    "source_language_code": source_language_code,
                    "target_language_code": target_language_code,
                    "model": self.translation_model,
                    "numerals_format": "international",
                }
                if self.translation_model == "mayura:v1":
                    payload["mode"] = mode
                    if output_script:
                        payload["output_script"] = output_script
                res = self._post_json("/translate", payload)
                translated_parts.append(res.get("translated_text", ""))
                last_request_id = res.get("request_id")
                detected_source = res.get("source_language_code") or detected_source
            return {
                "request_id": last_request_id,
                "translated_text": " ".join(part.strip() for part in translated_parts if part.strip()),
                "source_language_code": detected_source,
                "target_language_code": target_language_code,
                "model": self.translation_model,
                "mode": "live",
            }
        except Exception as exc:
            logger.warning("Sarvam /translate failed: %s", exc)
            if self.demo_mode:
                return self._demo_translate(text, source_language_code, target_language_code, mode)
            raise ExternalAIServiceError(f"Sarvam translation failed: {type(exc).__name__}") from exc

    def speech_to_text(
        self,
        audio_bytes: bytes,
        filename: str = "audio.wav",
        content_type: str = "audio/wav",
        *,
        language_code: str | None = None,
        mode: str = "transcribe",
    ) -> dict[str, Any]:
        """Call POST /speech-to-text (multipart/form-data)."""
        if not self.is_live:
            return {
                "request_id": "demo-stt-001",
                "transcript": "Demo mode transcript: Mera monthly budget aur emergency fund kaise plan karu?",
                "language_code": language_code or "hi-IN",
                "model": self.stt_model,
                "output_mode": mode,
                "audio_bytes_received": len(audio_bytes),
                "mode": "demo_fallback",
            }

        data: dict[str, Any] = {
            "model": self.stt_model,
            "mode": mode,
        }
        if language_code and language_code != "auto":
            data["language_code"] = language_code
        files = {"file": (filename, audio_bytes, content_type)}

        try:
            res = self._post_multipart("/speech-to-text", files=files, data=data)
            res["model"] = self.stt_model
            res["output_mode"] = mode
            res["mode"] = "live"
            return res
        except Exception as exc:
            logger.warning("Sarvam /speech-to-text failed: %s", exc)
            if self.demo_mode:
                return {
                    "request_id": "demo-stt-fallback",
                    "transcript": "Demo mode transcript fallback (Sarvam API unreachable).",
                    "language_code": language_code or "en-IN",
                    "model": self.stt_model,
                    "output_mode": mode,
                    "audio_bytes_received": len(audio_bytes),
                    "mode": "demo_fallback",
                }
            raise ExternalAIServiceError(f"Sarvam speech-to-text failed: {type(exc).__name__}") from exc

    def text_to_speech(
        self,
        text: str,
        *,
        target_language_code: str = "hi-IN",
        speaker: str | None = None,
        pace: float = 1.0,
        speech_sample_rate: int = 22050,
    ) -> dict[str, Any]:
        """Call POST /text-to-speech (returns base64 WAV in audios[])."""
        trimmed = text[:2500]
        chosen_speaker = speaker or self._default_tts_speaker()
        if not self.is_live:
            return {
                "request_id": "demo-tts-001",
                "audios": [_DEMO_SILENT_WAV_B64],
                "target_language_code": target_language_code,
                "model": self.tts_model,
                "speaker": chosen_speaker,
                "audio_format": "wav_base64",
                "mode": "demo_fallback",
            }

        payload = {
            "text": trimmed,
            "target_language_code": target_language_code,
            "model": self.tts_model,
            "speaker": chosen_speaker,
            "pace": pace,
            "speech_sample_rate": speech_sample_rate,
        }
        try:
            res = self._post_json("/text-to-speech", payload)
            res["target_language_code"] = target_language_code
            res["model"] = self.tts_model
            res["speaker"] = chosen_speaker
            res["audio_format"] = "wav_base64"
            res["mode"] = "live"
            return res
        except Exception as exc:
            logger.warning("Sarvam /text-to-speech failed: %s", exc)
            if self.demo_mode:
                return {
                    "request_id": "demo-tts-fallback",
                    "audios": [_DEMO_SILENT_WAV_B64],
                    "target_language_code": target_language_code,
                    "model": self.tts_model,
                    "speaker": chosen_speaker,
                    "audio_format": "wav_base64",
                    "mode": "demo_fallback",
                }
            raise ExternalAIServiceError(f"Sarvam text-to-speech failed: {type(exc).__name__}") from exc

    @staticmethod
    def _demo_detect_language(text: str) -> dict[str, Any]:
        tokens = set(re.findall(r"[a-zA-Z]+", text.lower()))
        if _DEVANAGARI_RE.search(text):
            words = set(text.split())
            is_marathi = bool(words & _MARATHI_MARKERS) or "ळ" in text
            return {
                "request_id": "demo-lid-001",
                "language_code": "mr-IN" if is_marathi else "hi-IN",
                "script_code": "Deva",
                "mode": "demo_fallback",
            }
        if len(tokens & _HINGLISH_MARKERS) >= 1:
            return {
                "request_id": "demo-lid-001",
                "language_code": "hi-IN",
                "script_code": "Latn",
                "mode": "demo_fallback",
            }
        return {
            "request_id": "demo-lid-001",
            "language_code": "en-IN",
            "script_code": "Latn",
            "mode": "demo_fallback",
        }

    def _demo_translate(
        self,
        text: str,
        source_language_code: str,
        target_language_code: str,
        mode: str,
    ) -> dict[str, Any]:
        label_map = {
            "hi-IN": "[Demo Hindi]",
            "mr-IN": "[Demo Marathi]",
            "en-IN": "[Demo English]",
        }
        prefix = label_map.get(target_language_code, f"[Demo {target_language_code}]")
        return {
            "request_id": "demo-translate-001",
            "translated_text": f"{prefix} {text}",
            "source_language_code": source_language_code,
            "target_language_code": target_language_code,
            "model": self.translation_model,
            "translation_style": mode,
            "mode": "demo_fallback",
        }


_active_sarvam_client: SarvamClient | None = None


def get_sarvam_client() -> SarvamClient:
    """Return the active SarvamClient instance (injectable in tests)."""
    global _active_sarvam_client
    if _active_sarvam_client is None:
        _active_sarvam_client = SarvamClient()
    return _active_sarvam_client


def set_sarvam_client(client: SarvamClient | None) -> None:
    """Override or reset the active SarvamClient instance."""
    global _active_sarvam_client
    _active_sarvam_client = client
