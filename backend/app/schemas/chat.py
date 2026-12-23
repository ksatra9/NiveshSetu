"""Pydantic schemas for persistent chatbot history, streaming, actions, and voice chat."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field
from app.ai.safety_validator import validate_components_safe

UILanguageCode = Literal["en", "hi", "mr", "hinglish", "gu", "ta", "bn", "te", "kn", "ml", "pa", "od"]
LanguageCode = Literal["en", "hi", "mr", "hinglish", "gu", "ta", "bn", "te", "kn", "ml", "pa", "od", "auto"]


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Conversation", max_length=160)
    language: UILanguageCode = "en"
    active_feature: Optional[str] = None
    session_context: dict[str, Any] = Field(default_factory=dict)


class ConversationUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=160)
    language: Optional[UILanguageCode] = None
    is_archived: Optional[bool] = None
    active_feature: Optional[str] = None


class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str = Field(..., min_length=1, max_length=4000)
    language: LanguageCode = "en"
    client_message_id: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatActionRequest(BaseModel):
    conversation_id: str
    action_type: str = Field(..., min_length=1, max_length=80)
    action_payload: dict[str, Any] = Field(default_factory=dict)
    client_message_id: Optional[str] = None


def validate_safe_components(components: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure interactive UI component JSON contains no executable HTML/JS."""
    return validate_components_safe(components)
