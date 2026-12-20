"""Pydantic schemas for Feature 11 — Interactive Financial Assessment."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class StartAssessmentRequest(BaseModel):
    user_id: Optional[str] = Field(default=None, max_length=64)
    difficulty: Optional[Literal["beginner", "intermediate", "advanced"]] = None
    topics: Optional[list[str]] = None
    num_questions: int = Field(default=5, ge=1, le=20)
    personalise_wording: bool = False
    preferred_language: str = "en"
    conversation_id: Optional[str] = None


class SubmitAnswerRequest(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=64)
    question_id: str = Field(..., min_length=1, max_length=64)
    user_answer: Any
    preferred_language: str = "en"


class StartAssessmentToolArgs(BaseModel):
    difficulty: Optional[Literal["beginner", "intermediate", "advanced"]] = None
    topics: Optional[list[str]] = None
    num_questions: int = Field(default=5, ge=1, le=20)
    preferred_language: str = "en"


class SubmitAnswerToolArgs(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=64)
    question_id: str = Field(..., min_length=1, max_length=64)
    user_answer: str


class GetAssessmentResultsToolArgs(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=64)
