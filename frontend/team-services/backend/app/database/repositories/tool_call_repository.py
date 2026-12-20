"""Repository for Table 19: agent_tool_calls (sanitised audit trail)."""

from typing import Any
from app.database.repositories.base import BaseRepository

_SECRET_KEYS = {"api_key", "token", "access_token", "password", "otp", "upi_pin", "secret", "authorization"}


def sanitise_payload(obj: Any) -> Any:
    """Recursively strip secrets, tokens, or credentials before storing tool call records."""
    if isinstance(obj, dict):
        return {
            k: ("[REDACTED]" if k.lower() in _SECRET_KEYS else sanitise_payload(v))
            for k, v in obj.items()
        }
    if isinstance(obj, list):
        return [sanitise_payload(i) for i in obj]
    return obj


class ToolCallRepository(BaseRepository):
    table_name = "agent_tool_calls"

    def record(
        self,
        *,
        conversation_id: str,
        tool_call_identifier: str,
        tool_name: str,
        input_parameters: dict[str, Any],
        output_result: dict[str, Any],
        message_id: str | None = None,
        feature_type: str | None = None,
        simulation_id: str | None = None,
        status: str = "completed",
        execution_time_ms: int | None = None,
        error_message: str | None = None,
    ) -> dict[str, Any]:
        return self._insert(
            {
                "conversation_id": conversation_id,
                "message_id": message_id,
                "tool_call_identifier": tool_call_identifier,
                "tool_name": tool_name,
                "feature_type": feature_type,
                "input_parameters": sanitise_payload(input_parameters),
                "output_result": sanitise_payload(output_result),
                "simulation_id": simulation_id,
                "status": status,
                "execution_time_ms": execution_time_ms,
                "error_message": error_message,
            },
            is_service_role=True,
        )

    def list_for_conversation(self, conversation_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        return self._select(
            filters={"conversation_id": conversation_id},
            order_by="started_at",
            desc=False,
            limit=limit,
        )
