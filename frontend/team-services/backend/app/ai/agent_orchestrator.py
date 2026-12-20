"""Backward-compatible thin wrapper delegating to the central NiveshSetuAgent."""

from typing import Any, Iterator
from app.ai.agent import NiveshSetuAgent
from app.ai.gemini_client import GeminiClient
from app.ai.sarvam_client import SarvamClient


def run_chat_turn(
    *,
    user_id: str,
    message: str,
    conversation_id: str | None = None,
    language: str = "en",
    client_message_id: str | None = None,
    audio_storage_path: str | None = None,
    message_type: str = "text",
    original_text: str | None = None,
    gemini_client: GeminiClient | None = None,
    sarvam_client: SarvamClient | None = None,
) -> dict[str, Any]:
    return NiveshSetuAgent(gemini_client=gemini_client, sarvam_client=sarvam_client).run_turn(
        user_id=user_id,
        conversation_id=conversation_id,
        message=message,
        language=language,
        client_message_id=client_message_id,
        message_type=message_type,
        audio_storage_path=audio_storage_path,
    )


def stream_chat_turn(
    *,
    user_id: str,
    message: str,
    conversation_id: str | None = None,
    language: str = "en",
    client_message_id: str | None = None,
    gemini_client: GeminiClient | None = None,
    sarvam_client: SarvamClient | None = None,
) -> Iterator[str]:
    return NiveshSetuAgent(gemini_client=gemini_client, sarvam_client=sarvam_client).stream_turn(
        user_id=user_id,
        conversation_id=conversation_id,
        message=message,
        language=language,
        client_message_id=client_message_id,
    )


def run_voice_chat_turn(
    *,
    user_id: str,
    audio_bytes: bytes,
    filename: str,
    content_type: str,
    conversation_id: str | None = None,
    language: str = "hi",
    sarvam_client: SarvamClient | None = None,
    gemini_client: GeminiClient | None = None,
) -> dict[str, Any]:
    return NiveshSetuAgent(gemini_client=gemini_client, sarvam_client=sarvam_client).handle_voice_turn(
        user_id=user_id,
        audio_bytes=audio_bytes,
        filename=filename,
        content_type=content_type,
        conversation_id=conversation_id,
        language=language,
    )
