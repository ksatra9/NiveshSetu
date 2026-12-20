"""Repository for Table 18: chat_messages (atomic sequence allocation & cursor pagination)."""

from typing import Any
from app.database.repositories.base import BaseRepository


class MessageRepository(BaseRepository):
    table_name = "chat_messages"

    def append_atomic(
        self,
        *,
        conversation_id: str,
        role: str,
        content: str,
        message_type: str = "text",
        language: str = "en",
        client_message_id: str | None = None,
        original_text: str | None = None,
        translated_text: str | None = None,
        audio_storage_path: str | None = None,
        components: list[dict[str, Any]] | None = None,
        suggested_questions: list[str] | None = None,
        warnings: list[str] | None = None,
        feature_type: str | None = None,
        model_name: str | None = None,
        metadata: dict[str, Any] | None = None,
        status: str = "completed",
    ) -> dict[str, Any]:
        if self.gateway.is_live:
            res = self.gateway.raw_client.rpc(
                "append_chat_message_atomic",
                {
                    "p_conversation_id": conversation_id,
                    "p_role": role,
                    "p_content": content,
                    "p_message_type": message_type,
                    "p_language": language,
                    "p_client_message_id": client_message_id,
                    "p_original_text": original_text,
                    "p_translated_text": translated_text,
                    "p_audio_storage_path": audio_storage_path,
                    "p_components": components or [],
                    "p_suggested_questions": suggested_questions or [],
                    "p_warnings": warnings or [],
                    "p_feature_type": feature_type,
                    "p_model_name": model_name,
                    "p_metadata": metadata or {},
                    "p_status": status,
                },
            ).execute()
            return res.data if isinstance(res.data, dict) else res.data[0]

        return self.gateway.memory_store.append_chat_message_atomic(
            conversation_id=conversation_id,
            role=role,
            content=content,
            message_type=message_type,
            language=language,
            client_message_id=client_message_id,
            original_text=original_text,
            translated_text=translated_text,
            audio_storage_path=audio_storage_path,
            components=components,
            suggested_questions=suggested_questions,
            warnings=warnings,
            feature_type=feature_type,
            model_name=model_name,
            metadata=metadata,
            status=status,
        )

    def update_message(self, message_id: str, patch: dict[str, Any]) -> dict[str, Any] | None:
        updated = self._update({"id": message_id}, patch, is_service_role=True)
        return updated[0] if updated else None

    def list_paginated(
        self,
        conversation_id: str,
        *,
        cursor_seq: int | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Cursor-based pagination ordered ascending by sequence_number."""
        if self.gateway.is_live:
            query = self.gateway.raw_client.table(self.table_name).select("*").eq("conversation_id", conversation_id)
            if cursor_seq is not None:
                query = query.lt("sequence_number", cursor_seq)
            all_msgs = list(reversed(query.order("sequence_number", desc=True).limit(limit+1).execute().data or []))
        else:
            all_msgs = self._select(filters={"conversation_id": conversation_id}, order_by="sequence_number", desc=False)
        if cursor_seq is not None:
            all_msgs = [m for m in all_msgs if m["sequence_number"] < cursor_seq]
        window = all_msgs[-limit:] if limit > 0 else all_msgs
        next_cursor = window[0]["sequence_number"] if len(all_msgs) > len(window) and window else None
        return {"messages": window, "next_cursor": next_cursor, "has_more": next_cursor is not None}

    def list_recent(self, conversation_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
        rows = self._select(filters={"conversation_id": conversation_id}, order_by="sequence_number", desc=False)
        return rows[-limit:] if limit > 0 else rows

    def count_for_conversation(self, conversation_id: str) -> int:
        return len(self._select(filters={"conversation_id": conversation_id}))
