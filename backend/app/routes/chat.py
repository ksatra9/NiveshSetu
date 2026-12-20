"""API routes for the central NiveshSetu AI Agent, persistent history, SSE streaming, actions, and voice."""

from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import StreamingResponse
from app.ai.agent import NiveshSetuAgent
from app.ai.conversation_manager import ConversationManager
from app.ai.language_pipeline import LanguagePipeline
from app.ai.response_builder import COMPONENT_TYPES
from app.ai.tool_registry import AgentToolRegistry, REQUIRED_AGENT_TOOLS
from app.config import get_settings
from app.database.auth import AuthenticatedUser, get_current_user
from app.database.repositories import ConversationRepository, MessageRepository, ToolCallRepository
from app.schemas.chat import (
    ChatActionRequest,
    ChatRequest,
    ConversationCreateRequest,
    ConversationUpdateRequest,
)

router = APIRouter(tags=["Persistent Chat & Agent"])


# --- Legacy-compatible /api/conversations* routes ---

@router.post("/api/conversations", summary="Create a new persistent conversation")
def create_conversation_endpoint(
    payload: ConversationCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    conv = ConversationRepository().create(
        user.user_id,
        title=payload.title,
        language=payload.language,
        active_feature=payload.active_feature,
        session_context=payload.session_context,
    )
    ConversationManager().create_conversation(
        user.user_id,
        title=payload.title,
        language=payload.language,
        active_feature=payload.active_feature,
        conversation_id=conv["id"],
        sync_supabase=False,
    )
    return {"conversation": conv}


@router.get("/api/conversations", summary="List user conversations ordered by latest activity")
def list_conversations_endpoint(
    search: Optional[str] = Query(default=None),
    include_archived: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    items = ConversationRepository().list_for_user(
        user.user_id,
        search=search,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )
    return {"conversations": items, "count": len(items)}


@router.get("/api/conversations/{conversation_id}", summary="Get conversation details and tool audit trail")
def get_conversation_endpoint(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    conv = ConversationRepository().get_owned(conversation_id, user.user_id)
    msgs = MessageRepository().list_paginated(conversation_id, limit=50)
    tools = ToolCallRepository().list_for_conversation(conversation_id, limit=50)
    return {"conversation": conv, "messages": msgs["messages"], "tool_calls": tools}


@router.patch("/api/conversations/{conversation_id}", summary="Rename, archive, or update conversation")
def update_conversation_endpoint(
    conversation_id: str,
    payload: ConversationUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    conv = ConversationRepository().update_owned(
        conversation_id,
        user.user_id,
        payload.model_dump(exclude_none=True),
    )
    return {"conversation": conv}


@router.delete("/api/conversations/{conversation_id}", summary="Delete a conversation and its messages")
def delete_conversation_endpoint(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    deleted = ConversationRepository().delete_owned(conversation_id, user.user_id)
    try:
        ConversationManager().delete_conversation(conversation_id, user.user_id)
    except Exception:
        pass
    return {"deleted": deleted, "conversation_id": conversation_id}


@router.get("/api/conversations/{conversation_id}/messages", summary="Cursor-paginated conversation message history")
def list_messages_endpoint(
    conversation_id: str,
    cursor_seq: Optional[int] = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    ConversationRepository().get_owned(conversation_id, user.user_id)
    return MessageRepository().list_paginated(conversation_id, cursor_seq=cursor_seq, limit=limit)


# --- Central Agent API Endpoints ---

@router.post("/api/chat", summary="Send a message to the central Gemini tool-calling agent")
def chat_endpoint(
    payload: ChatRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return NiveshSetuAgent().run_turn(
        user_id=user.user_id,
        conversation_id=payload.conversation_id,
        message=payload.message,
        language=payload.language,
        client_message_id=payload.client_message_id,
    )


@router.post("/api/chat/stream", summary="Stream assistant reply and structured agent events over SSE")
def chat_stream_endpoint(
    payload: ChatRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> StreamingResponse:
    return StreamingResponse(
        NiveshSetuAgent().stream_turn(
            user_id=user.user_id,
            conversation_id=payload.conversation_id,
            message=payload.message,
            language=payload.language,
            client_message_id=payload.client_message_id,
        ),
        media_type="text/event-stream",
    )


@router.post("/api/chat/action", summary="Handle an interactive card button or form action inside chat")
def chat_action_endpoint(
    payload: ChatActionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return NiveshSetuAgent().handle_action(
        user_id=user.user_id,
        conversation_id=payload.conversation_id,
        action_type=payload.action_type,
        action_payload=payload.action_payload,
        client_message_id=payload.client_message_id,
    )


@router.post("/api/chat/voice", summary="Upload audio, run Sarvam STT -> Agent -> Sarvam TTS, store privately")
async def chat_voice_endpoint(
    file: UploadFile = File(...),
    conversation_id: Optional[str] = Form(default=None),
    language: str = Form(default="hi"),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    audio_bytes = await file.read(5000001)
    if len(audio_bytes)>5000000:
        from fastapi import HTTPException
        raise HTTPException(413, "Audio too large.")
    return NiveshSetuAgent().handle_voice_turn(
        user_id=user.user_id,
        audio_bytes=audio_bytes,
        filename=file.filename or "voice.wav",
        content_type=file.content_type or "audio/wav",
        conversation_id=conversation_id,
        language=language,
    )


@router.get("/api/chat/history/{conversation_id}", summary="Get owned conversation history and session state")
def chat_history_endpoint(
    conversation_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return ConversationManager().get_history(conversation_id, user.user_id, limit=limit)


@router.get("/api/chat/conversations", summary="List authenticated user's agent conversations")
def chat_conversations_list_endpoint(
    include_archived: bool = Query(default=False),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    items = ConversationManager().list_conversations(
        user.user_id,
        include_archived=include_archived,
        limit=limit,
        offset=offset,
    )
    return {"conversations": items, "count": len(items)}


@router.delete("/api/chat/conversations/{conversation_id}", summary="Delete an authenticated user's agent conversation")
def chat_conversation_delete_endpoint(
    conversation_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    deleted = ConversationManager().delete_conversation(conversation_id, user.user_id)
    return {"deleted": deleted, "conversation_id": conversation_id}


@router.get("/api/agent/capabilities", summary="List public agent capabilities, tools, languages, and guardrails")
def agent_capabilities_endpoint() -> dict:
    settings = get_settings()
    reg = AgentToolRegistry(user_id="capabilities_readonly")
    tools = reg.describe_capabilities()
    return {
        "agent": "NiveshSetu AI Central Companion",
        "version": settings.APP_VERSION,
        "model": settings.GEMINI_MODEL,
        "supported_languages": LanguagePipeline.supported_languages(),
        "required_tools_count": len(REQUIRED_AGENT_TOOLS),
        "required_tools": list(REQUIRED_AGENT_TOOLS),
        "registered_gemini_tools_count": len(tools),
        "tools": tools,
        "component_types": list(COMPONENT_TYPES),
        "sse_events": [
            "message_start",
            "tool_started",
            "tool_completed",
            "text_delta",
            "component",
            "warning",
            "message_complete",
            "error",
        ],
        "limits": {
            "max_tool_rounds": settings.AGENT_MAX_TOOL_ROUNDS,
            "max_tool_calls_per_turn": settings.AGENT_MAX_TOOL_CALLS_PER_TURN,
            "tool_timeout_seconds": settings.AGENT_TOOL_TIMEOUT_SECONDS,
            "tool_max_retries": settings.AGENT_TOOL_MAX_RETRIES,
            "chat_context_message_limit": settings.CHAT_CONTEXT_MESSAGE_LIMIT,
        },
        "architecture": {
            "rag": False,
            "vector_db": False,
            "custom_ml_training": False,
            "langchain": False,
            "standalone_dashboards_ai_independent": True,
        },
        "safety_guardrails": [
            "No real financial transaction execution",
            "No guaranteed return promises",
            "No regulated specific stock/fund buy-sell recommendations",
            "Credential blocking (OTP, UPI PIN, CVV, passwords, card numbers)",
            "Prompt-injection data isolation",
            "XSS-free typed UI component validation",
            "Python-only deterministic financial calculations",
        ],
    }
