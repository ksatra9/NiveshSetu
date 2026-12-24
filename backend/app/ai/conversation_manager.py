"""SQLite-backed conversation & session state manager synced with Supabase repositories.

Stores conversation ID, user ID, message history, preferred language, financial profile
reference, learning progress snapshot, active simulation session, assessment state,
and sanitised tool execution summaries with strict per-user isolation.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import uuid
from typing import Any, Iterator
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session
from app.ai.safety_validator import redact_sensitive_fields
from app.core.exceptions import ResourceNotFoundError
from app.database.legacy_compat import SessionLocal, init_db
from app.database.repositories import ConversationRepository, MessageRepository, ToolCallRepository
from app.models.db_models import AgentConversation, AgentMessage, AgentToolSummary

_TABLES_ENSURED = False


def _ensure_tables() -> None:
    global _TABLES_ENSURED
    if not _TABLES_ENSURED:
        init_db()
        _TABLES_ENSURED = True


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _json_loads(raw: str | None, fallback: Any) -> Any:
    if not raw:
        return fallback
    try:
        return json.loads(raw)
    except Exception:
        return fallback


def _conv_to_dict(row: AgentConversation) -> dict[str, Any]:
    return {
        "id": row.conversation_id,
        "conversation_id": row.conversation_id,
        "user_id": row.user_id,
        "title": row.title,
        "language": row.preferred_language,
        "preferred_language": row.preferred_language,
        "active_feature": row.active_feature,
        "financial_profile_ref": row.financial_profile_ref,
        "learning_progress": _json_loads(row.learning_progress_json, {}),
        "active_simulation": _json_loads(row.active_simulation_json, {}),
        "assessment_state": _json_loads(row.assessment_state_json, {}),
        "context_summary": row.context_summary,
        "is_archived": row.is_archived,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _msg_to_dict(row: AgentMessage) -> dict[str, Any]:
    return {
        "id": row.message_id,
        "message_id": row.message_id,
        "conversation_id": row.conversation_id,
        "user_id": row.user_id,
        "sequence_number": row.sequence_number,
        "role": row.role,
        "content": row.content,
        "original_text": row.original_text,
        "translated_text": row.translated_text,
        "language": row.language,
        "intent": row.intent,
        "message_type": row.message_type,
        "components": _json_loads(row.components_json, []),
        "tool_calls": _json_loads(row.tool_calls_json, []),
        "suggested_questions": _json_loads(row.suggested_questions_json, []),
        "warnings": _json_loads(row.warnings_json, []),
        "simulation": bool(row.simulation),
        "audio_storage_path": row.audio_storage_path,
        "client_message_id": row.client_message_id,
        "status": row.status,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def _tool_summary_to_dict(row: AgentToolSummary) -> dict[str, Any]:
    return {
        "id": row.id,
        "conversation_id": row.conversation_id,
        "message_id": row.message_id,
        "tool_call_id": row.tool_call_id,
        "tool_name": row.tool_name,
        "status": row.status,
        "execution_time_ms": row.execution_time_ms,
        "input_summary": _json_loads(row.sanitised_input_json, {}),
        "output_summary": _json_loads(row.sanitised_output_summary_json, {}),
        "error_message": row.error_message,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


class ConversationManager:
    """Thread-safe SQLite conversation store mirrored to Supabase repositories."""

    def __init__(self, session_factory=None) -> None:
        from app.database.supabase_client import get_supabase_gateway
        self._live = get_supabase_gateway().is_live
        self._session_factory = session_factory or SessionLocal
        if session_factory is None and not self._live:
            _ensure_tables()

    @contextmanager
    def _session(self) -> Iterator[Session]:
        sess: Session = self._session_factory()
        try:
            yield sess
            sess.commit()
        except Exception:
            sess.rollback()
            raise
        finally:
            sess.close()

    def create_conversation(
        self,
        user_id: str,
        *,
        title: str = "New Conversation",
        language: str = "en",
        active_feature: str | None = None,
        financial_profile_ref: str | None = None,
        conversation_id: str | None = None,
        sync_supabase: bool = True,
    ) -> dict[str, Any]:
        supa_conv: dict[str, Any] | None = None
        if sync_supabase:
            try:
                supa_conv = ConversationRepository().create(
                    user_id,
                    title=title,
                    language=language,
                    active_feature=active_feature,
                )
                conversation_id = conversation_id or supa_conv["id"]
            except Exception:
                from app.database.supabase_client import get_supabase_gateway
                if get_supabase_gateway().is_live:
                    raise

        if self._live:
            return self.get_conversation(conversation_id, user_id)
        cid = conversation_id or f"conv_{uuid.uuid4().hex[:12]}"
        with self._session() as db:
            existing = db.get(AgentConversation, cid)
            if existing is not None:
                if existing.user_id != user_id:
                    raise ResourceNotFoundError(f"Conversation '{cid}' not found.")
                return _conv_to_dict(existing)
            row = AgentConversation(
                conversation_id=cid,
                user_id=user_id,
                title=title[:160],
                preferred_language=language,
                active_feature=active_feature,
                financial_profile_ref=financial_profile_ref or user_id,
                created_at=_utcnow(),
                updated_at=_utcnow(),
            )
            db.add(row)
            db.flush()
            return _conv_to_dict(row)

    def ensure_synced_from_supabase(self, conversation_id: str, user_id: str) -> dict[str, Any]:
        """Verify ownership across SQLite or Supabase and ensure a SQLite row exists."""
        if self._live:
            row = ConversationRepository().get_owned(conversation_id, user_id)
            context = row.get("session_context") or {}
            return {**row, "preferred_language": row["language"],
                    **{k: context.get(k, {}) for k in ("active_simulation", "assessment_state", "learning_progress")}}
        with self._session() as db:
            row = db.get(AgentConversation, conversation_id)
            if row is not None:
                if row.user_id != user_id:
                    raise ResourceNotFoundError(f"Conversation '{conversation_id}' not found.")
                return _conv_to_dict(row)

        # Fallback lookup in Supabase repository (raises 404 if unowned or missing)
        supa_conv = ConversationRepository().get_owned(conversation_id, user_id)
        return self.create_conversation(
            user_id,
            title=supa_conv.get("title", "New Conversation"),
            language=supa_conv.get("language", "en"),
            active_feature=supa_conv.get("active_feature"),
            conversation_id=conversation_id,
            sync_supabase=False,
        )

    def get_conversation(self, conversation_id: str, user_id: str) -> dict[str, Any]:
        return self.ensure_synced_from_supabase(conversation_id, user_id)

    def list_conversations(
        self,
        user_id: str,
        *,
        include_archived: bool = False,
        limit: int = 30,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        if self._live:
            return ConversationRepository().list_for_user(user_id, include_archived=include_archived, limit=limit, offset=offset)
        with self._session() as db:
            stmt = select(AgentConversation).where(AgentConversation.user_id == user_id)
            if not include_archived:
                stmt = stmt.where(AgentConversation.is_archived.is_(False))
            stmt = stmt.order_by(desc(AgentConversation.updated_at)).offset(offset).limit(limit)
            rows = db.execute(stmt).scalars().all()
            return [_conv_to_dict(r) for r in rows]

    def get_history(
        self,
        conversation_id: str,
        user_id: str,
        *,
        limit: int = 50,
    ) -> dict[str, Any]:
        conv = self.get_conversation(conversation_id, user_id)
        if self._live:
            return {"conversation": conv, "messages": MessageRepository().list_paginated(conversation_id, limit=limit)["messages"],
                    "tool_summaries": ToolCallRepository().list_for_conversation(conversation_id, limit=limit*2),
                    **{k: conv[k] for k in ("active_simulation", "assessment_state", "learning_progress")}}
        with self._session() as db:
            msg_stmt = (
                select(AgentMessage)
                .where(AgentMessage.conversation_id == conversation_id, AgentMessage.user_id == user_id)
                .order_by(AgentMessage.sequence_number.asc())
                .limit(limit)
            )
            messages = [_msg_to_dict(m) for m in db.execute(msg_stmt).scalars().all()]

            tool_stmt = (
                select(AgentToolSummary)
                .where(AgentToolSummary.conversation_id == conversation_id, AgentToolSummary.user_id == user_id)
                .order_by(AgentToolSummary.created_at.asc())
                .limit(limit * 2)
            )
            tool_summaries = [_tool_summary_to_dict(t) for t in db.execute(tool_stmt).scalars().all()]

        return {
            "conversation": conv,
            "messages": messages,
            "tool_summaries": tool_summaries,
            "active_simulation": conv.get("active_simulation") or {},
            "assessment_state": conv.get("assessment_state") or {},
            "learning_progress": conv.get("learning_progress") or {},
        }

    def list_recent_messages(
        self,
        conversation_id: str,
        user_id: str,
        *,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        if self._live:
            self.get_conversation(conversation_id, user_id)
            return MessageRepository().list_paginated(conversation_id, limit=limit)["messages"]
        with self._session() as db:
            stmt = (
                select(AgentMessage)
                .where(AgentMessage.conversation_id == conversation_id, AgentMessage.user_id == user_id)
                .order_by(desc(AgentMessage.sequence_number))
                .limit(limit)
            )
            rows = list(db.execute(stmt).scalars().all())
            rows.reverse()
            return [_msg_to_dict(r) for r in rows]

    def find_deduplicated_reply(
        self,
        conversation_id: str,
        user_id: str,
        client_message_id: str,
    ) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        if not client_message_id:
            return None, None
        if self._live:
            self.get_conversation(conversation_id, user_id)
            table = MessageRepository().gateway.raw_client.table("chat_messages")
            user_rows = table.select("*").eq("conversation_id", conversation_id).eq("client_message_id", client_message_id).limit(1).execute().data
            if not user_rows:
                return None, None
            replies = table.select("*").eq("conversation_id", conversation_id).eq("role", "assistant").contains(
                "metadata", {"reply_to_client_message_id": client_message_id}).limit(1).execute().data
            return user_rows[0], replies[0] if replies else None
        with self._session() as db:
            user_row = db.execute(
                select(AgentMessage).where(
                    AgentMessage.conversation_id == conversation_id,
                    AgentMessage.user_id == user_id,
                    AgentMessage.role == "user",
                    AgentMessage.client_message_id == client_message_id,
                )
            ).scalar_one_or_none()
            asst_row = db.execute(
                select(AgentMessage).where(
                    AgentMessage.conversation_id == conversation_id,
                    AgentMessage.user_id == user_id,
                    AgentMessage.role == "assistant",
                    AgentMessage.client_message_id == client_message_id,
                )
            ).scalar_one_or_none()
            return (
                _msg_to_dict(user_row) if user_row else None,
                _msg_to_dict(asst_row) if asst_row else None,
            )

    def append_message(
        self,
        *,
        conversation_id: str,
        user_id: str,
        role: str,
        content: str,
        language: str = "en",
        intent: str | None = None,
        message_type: str = "text",
        original_text: str | None = None,
        translated_text: str | None = None,
        components: list[dict[str, Any]] | None = None,
        tool_calls: list[dict[str, Any]] | None = None,
        suggested_questions: list[str] | None = None,
        warnings: list[str] | None = None,
        simulation: bool = False,
        audio_storage_path: str | None = None,
        client_message_id: str | None = None,
        status: str = "completed",
        message_id: str | None = None,
        sync_supabase: bool = True,
    ) -> dict[str, Any]:
        supa_msg_id = message_id
        if sync_supabase:
            try:
                supa_msg = MessageRepository().append_atomic(
                    conversation_id=conversation_id,
                    role=role,
                    content=content,
                    message_type=message_type,
                    language=language,
                    client_message_id=client_message_id if role == "user" else None,
                    original_text=original_text or content,
                    translated_text=translated_text,
                    components=components or [],
                    suggested_questions=suggested_questions or [],
                    warnings=warnings or [],
                    feature_type=intent,
                    audio_storage_path=audio_storage_path,
                    metadata={"reply_to_client_message_id": client_message_id} if (role == "assistant" and client_message_id) else {},
                    status=status,
                )
                supa_msg_id = supa_msg["id"]
            except Exception:
                from app.database.supabase_client import get_supabase_gateway
                if get_supabase_gateway().is_live:
                    raise

        if self._live:
            return supa_msg
        mid = supa_msg_id or f"msg_{uuid.uuid4().hex[:12]}"
        with self._session() as db:
            existing = db.get(AgentMessage, mid)
            if existing is not None:
                return _msg_to_dict(existing)
            max_seq = db.execute(
                select(func.max(AgentMessage.sequence_number)).where(AgentMessage.conversation_id == conversation_id)
            ).scalar() or 0
            row = AgentMessage(
                message_id=mid,
                conversation_id=conversation_id,
                user_id=user_id,
                sequence_number=max_seq + 1,
                role=role,
                content=content,
                original_text=original_text or content,
                translated_text=translated_text,
                language=language,
                intent=intent,
                message_type=message_type,
                components_json=json.dumps(components or []),
                tool_calls_json=json.dumps(tool_calls or []),
                suggested_questions_json=json.dumps(suggested_questions or []),
                warnings_json=json.dumps(warnings or []),
                simulation=simulation,
                audio_storage_path=audio_storage_path,
                client_message_id=client_message_id,
                status=status,
                created_at=_utcnow(),
            )
            db.add(row)
            conv = db.get(AgentConversation, conversation_id)
            if conv is not None and conv.user_id == user_id:
                conv.updated_at = _utcnow()
            db.flush()
            return _msg_to_dict(row)

    def update_message_audio_path(self, message_id: str, user_id: str, audio_storage_path: str) -> None:
        if self._live:
            repo = MessageRepository()
            rows = repo._select(filters={"id":message_id}, limit=1)
            if rows:
                self.get_conversation(rows[0]["conversation_id"], user_id)
                repo.update_message(message_id, {"audio_storage_path": audio_storage_path})
            return
        with self._session() as db:
            row = db.get(AgentMessage, message_id)
            if row is not None and row.user_id == user_id:
                row.audio_storage_path = audio_storage_path
        try:
            MessageRepository().update_message(message_id, {"audio_storage_path": audio_storage_path})
        except Exception:
            pass

    def record_tool_summary(
        self,
        *,
        conversation_id: str,
        user_id: str,
        message_id: str | None,
        tool_call_id: str,
        tool_name: str,
        status: str,
        execution_time_ms: int,
        input_parameters: dict[str, Any],
        output_summary: dict[str, Any],
        feature_type: str = "central_agent",
        error_message: str | None = None,
        sync_supabase: bool = True,
    ) -> dict[str, Any]:
        safe_in = redact_sensitive_fields(input_parameters)
        safe_out = redact_sensitive_fields(output_summary)
        if self._live:
            self.get_conversation(conversation_id, user_id)
            return ToolCallRepository().record(
                conversation_id=conversation_id, message_id=message_id, tool_call_identifier=tool_call_id,
                tool_name=tool_name, feature_type=feature_type, input_parameters=safe_in,
                output_result=safe_out, status=status, execution_time_ms=execution_time_ms, error_message=error_message)
        with self._session() as db:
            row = AgentToolSummary(
                conversation_id=conversation_id,
                message_id=message_id,
                user_id=user_id,
                tool_call_id=tool_call_id,
                tool_name=tool_name,
                status=status,
                execution_time_ms=execution_time_ms,
                sanitised_input_json=json.dumps(safe_in),
                sanitised_output_summary_json=json.dumps(safe_out),
                error_message=error_message,
                created_at=_utcnow(),
            )
            db.add(row)
            db.flush()
            result = _tool_summary_to_dict(row)

        if sync_supabase:
            try:
                ToolCallRepository().record(
                    conversation_id=conversation_id,
                    message_id=message_id,
                    tool_call_identifier=tool_call_id,
                    tool_name=tool_name,
                    feature_type=feature_type,
                    input_parameters=safe_in,
                    output_result=safe_out,
                    status=status,
                    execution_time_ms=execution_time_ms,
                    error_message=error_message,
                )
            except Exception:
                from app.database.supabase_client import get_supabase_gateway
                if get_supabase_gateway().is_live:
                    raise
        return result

    def update_session_state(
        self,
        conversation_id: str,
        user_id: str,
        *,
        preferred_language: str | None = None,
        active_feature: str | None = None,
        learning_progress: dict[str, Any] | None = None,
        active_simulation: dict[str, Any] | None = None,
        assessment_state: dict[str, Any] | None = None,
        context_summary: str | None = None,
        sync_supabase: bool = True,
    ) -> dict[str, Any]:
        if self._live:
            conv = self.get_conversation(conversation_id, user_id)
            context = dict(conv.get("session_context") or {})
            for key, value in (("active_simulation",active_simulation), ("assessment_state",assessment_state),
                               ("learning_progress",learning_progress)):
                if value is not None:
                    context[key] = value
            patch = {"language":preferred_language, "active_feature":active_feature,
                     "context_summary":context_summary, "session_context":context}
            ConversationRepository().update_owned(conversation_id, user_id, {k:v for k,v in patch.items() if v is not None})
            return self.get_conversation(conversation_id, user_id)
        with self._session() as db:
            row = db.get(AgentConversation, conversation_id)
            if row is None or row.user_id != user_id:
                raise ResourceNotFoundError(f"Conversation '{conversation_id}' not found.")
            if preferred_language is not None:
                row.preferred_language = preferred_language
            if active_feature is not None:
                row.active_feature = active_feature
            if learning_progress is not None:
                row.learning_progress_json = json.dumps(learning_progress)
            if active_simulation is not None:
                row.active_simulation_json = json.dumps(active_simulation)
            if assessment_state is not None:
                row.assessment_state_json = json.dumps(assessment_state)
            if context_summary is not None:
                row.context_summary = context_summary
            row.updated_at = _utcnow()
            db.flush()
            out = _conv_to_dict(row)

        if sync_supabase:
            try:
                ConversationRepository().update_owned(
                    conversation_id,
                    user_id,
                    {
                        "active_feature": out["active_feature"],
                        "language": out["preferred_language"],
                        "context_summary": out["context_summary"],
                        "session_context": {
                            "active_simulation": out["active_simulation"],
                            "assessment_state": out["assessment_state"],
                        },
                    },
                )
            except Exception:
                from app.database.supabase_client import get_supabase_gateway
                if get_supabase_gateway().is_live:
                    raise
        return out

    def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        # Ensure user owns this conversation in SQLite or Supabase
        self.get_conversation(conversation_id, user_id)
        if self._live:
            return ConversationRepository().delete_owned(conversation_id, user_id)
        with self._session() as db:
            db.query(AgentToolSummary).filter(
                AgentToolSummary.conversation_id == conversation_id,
                AgentToolSummary.user_id == user_id,
            ).delete()
            db.query(AgentMessage).filter(
                AgentMessage.conversation_id == conversation_id,
                AgentMessage.user_id == user_id,
            ).delete()
            deleted = db.query(AgentConversation).filter(
                AgentConversation.conversation_id == conversation_id,
                AgentConversation.user_id == user_id,
            ).delete()
        try:
            ConversationRepository().delete_owned(conversation_id, user_id)
        except Exception:
            pass
        return deleted > 0
