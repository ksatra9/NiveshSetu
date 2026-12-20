"""Pydantic schemas for Feature 12 — Multilingual AI Financial Companion."""

from typing import Literal, Optional
from pydantic import BaseModel, Field

SupportedLang = Literal["en", "hi", "mr", "hinglish"]


class DetectLanguageRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    source_language: str = Field(default="auto", description="auto, en, hi, mr, hinglish, or BCP-47 code.")
    target_language: SupportedLang = "hi"
    mode: Literal["formal", "modern-colloquial", "classic-colloquial", "code-mixed"] = "modern-colloquial"


class SpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2500)
    language: SupportedLang = "hi"
    speaker: Optional[str] = None
    pace: float = Field(default=1.0, ge=0.5, le=2.0)
    speech_sample_rate: Literal[8000, 16000, 22050, 24000, 32000, 44100, 48000] = 22050
    conversation_id: Optional[str] = None
    save_to_storage: bool = False


class ProcessMultilingualRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    target_language: SupportedLang = "hinglish"
    conversation_id: Optional[str] = None


class DetectLanguageToolArgs(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class TranslateFinancialTextToolArgs(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    source_language: str = "auto"
    target_language: SupportedLang = "hi"


class ProcessMultilingualToolArgs(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    target_language: SupportedLang = "hinglish"
