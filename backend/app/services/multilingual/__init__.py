"""Independent Sarvam AI Multilingual module exports."""

from app.services.multilingual.service import (
    detect_language,
    generate_speech,
    get_supported_languages,
    localise_financial_response,
    preserve_financial_values,
    process_multilingual_message,
    speech_to_text,
    text_to_speech,
    transcribe_audio,
    translate_text,
)
from app.services.multilingual.tools import (
    execute_multilingual_tool,
    get_multilingual_tool_declarations,
)

__all__ = [
    "detect_language",
    "translate_text",
    "speech_to_text",
    "transcribe_audio",
    "text_to_speech",
    "generate_speech",
    "localise_financial_response",
    "preserve_financial_values",
    "process_multilingual_message",
    "get_supported_languages",
    "get_multilingual_tool_declarations",
    "execute_multilingual_tool",
]
