"""Validated tool executor with timeouts, bounded retries, loop prevention, and redaction."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
import json
import math
import time
import uuid
from typing import Any
from pydantic import ValidationError
from app.ai.safety_validator import redact_sensitive_fields
from app.config import get_settings
from app.core.exceptions import ConsentRequiredError, InvalidInputError, SensitiveDataError

_NON_RETRYABLE = (PermissionError, ValidationError, ValueError, InvalidInputError, ConsentRequiredError, SensitiveDataError)


@dataclass
class ToolExecutionRecord:
    """Sanitised execution record safe for DB logging and SSE streaming."""

    tool_call_id: str
    tool_name: str
    status: str  # completed | failed | skipped
    execution_time_ms: int
    sanitised_input: dict[str, Any] = field(default_factory=dict)
    output_summary: dict[str, Any] = field(default_factory=dict)
    raw_result: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None

    def to_sse_started(self) -> dict[str, Any]:
        return {
            "tool_call_id": self.tool_call_id,
            "name": self.tool_name,
            "status": "started",
        }

    def to_sse_completed(self) -> dict[str, Any]:
        return {
            "tool_call_id": self.tool_call_id,
            "name": self.tool_name,
            "status": self.status,
            "execution_time_ms": self.execution_time_ms,
        }

    def to_summary(self) -> dict[str, Any]:
        return {
            "name": self.tool_name,
            "status": self.status,
            "execution_time_ms": self.execution_time_ms,
        }


def _sanitize_finite_numbers(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(value, dict):
        return {k: _sanitize_finite_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_finite_numbers(v) for v in value]
    return value


def _build_output_summary(result: dict[str, Any]) -> dict[str, Any]:
    """Return compact metadata only — never dump raw sensitive financial arrays into events."""
    keys = list(result.keys())[:10]
    summary: dict[str, Any] = {"top_keys": keys}
    if "feature" in result:
        summary["feature"] = result["feature"]
    if "status" in result:
        summary["status"] = result["status"]
    if "error" in result:
        summary["error"] = str(result["error"])[:200]
    return redact_sensitive_fields(summary)


class ToolExecutor:
    """Executes allowlisted tools with strict Pydantic checks, timeouts, retries, and loop guard."""

    def __init__(
        self,
        registry: Any,
        *,
        max_rounds: int | None = None,
        max_calls: int | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        settings = get_settings()
        self.registry = registry
        self.max_rounds = settings.AGENT_MAX_TOOL_ROUNDS if max_rounds is None else max_rounds
        self.max_calls = settings.AGENT_MAX_TOOL_CALLS_PER_TURN if max_calls is None else max_calls
        self.timeout_seconds = settings.AGENT_TOOL_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds
        self.max_retries = settings.AGENT_TOOL_MAX_RETRIES if max_retries is None else max_retries
        self._seen_calls: set[tuple[str, str]] = set()
        self._call_count = 0

    def reset_turn(self) -> None:
        self._seen_calls.clear()
        self._call_count = 0

    def execute_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> ToolExecutionRecord:
        tool_call_id = f"tc_{uuid.uuid4().hex[:10]}"
        args = dict(arguments or {})
        safe_in = redact_sensitive_fields(args)
        t0 = time.perf_counter()

        # 1. Allowlist enforcement
        if tool_name not in self.registry.allowlist:
            return ToolExecutionRecord(
                tool_call_id=tool_call_id,
                tool_name=tool_name,
                status="failed",
                execution_time_ms=0,
                sanitised_input=safe_in,
                output_summary={"error": "Tool not allowed."},
                raw_result={"error": f"Tool '{tool_name}' is not permitted."},
                error_message=f"Tool '{tool_name}' is not in the allowlist.",
            )

        # 2. Call-budget enforcement
        if self._call_count >= self.max_calls:
            return ToolExecutionRecord(
                tool_call_id=tool_call_id,
                tool_name=tool_name,
                status="skipped",
                execution_time_ms=0,
                sanitised_input=safe_in,
                output_summary={"error": "Max tool calls reached."},
                raw_result={"error": "Maximum tool execution limit reached for this turn."},
                error_message="Maximum tool calls per turn exceeded.",
            )

        # 3. Duplicate/loop prevention
        canonical_args = json.dumps(args, sort_keys=True, default=str)
        sig = (tool_name, canonical_args)
        if sig in self._seen_calls:
            return ToolExecutionRecord(
                tool_call_id=tool_call_id,
                tool_name=tool_name,
                status="skipped",
                execution_time_ms=0,
                sanitised_input=safe_in,
                output_summary={"error": "Duplicate tool call prevented."},
                raw_result={"error": "This exact tool call was already executed in this turn."},
                error_message="Loop prevention blocked repeated identical tool call.",
            )
        self._seen_calls.add(sig)
        self._call_count += 1

        # 4. Execute with timeout & bounded retry for transient failures
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                with ThreadPoolExecutor(max_workers=1) as pool:
                    fut = pool.submit(self.registry.execute, tool_name, args)
                    result = fut.result(timeout=self.timeout_seconds)
                if not isinstance(result, dict):
                    result = {"result": result}
                sanitised = redact_sensitive_fields(_sanitize_finite_numbers(result))
                ms = int((time.perf_counter() - t0) * 1000)
                return ToolExecutionRecord(
                    tool_call_id=tool_call_id,
                    tool_name=tool_name,
                    status="completed",
                    execution_time_ms=ms,
                    sanitised_input=safe_in,
                    output_summary=_build_output_summary(sanitised),
                    raw_result=sanitised,
                )
            except FuturesTimeoutError:
                ms = int((time.perf_counter() - t0) * 1000)
                msg = f"Tool '{tool_name}' timed out after {self.timeout_seconds}s."
                return ToolExecutionRecord(
                    tool_call_id=tool_call_id,
                    tool_name=tool_name,
                    status="failed",
                    execution_time_ms=ms,
                    sanitised_input=safe_in,
                    output_summary={"error": msg},
                    raw_result={"error": msg},
                    error_message=msg,
                )
            except _NON_RETRYABLE as exc:
                ms = int((time.perf_counter() - t0) * 1000)
                msg = str(exc)
                return ToolExecutionRecord(
                    tool_call_id=tool_call_id,
                    tool_name=tool_name,
                    status="failed",
                    execution_time_ms=ms,
                    sanitised_input=safe_in,
                    output_summary={"error": msg[:200]},
                    raw_result={"error": msg, "validation_error": True},
                    error_message=msg,
                )
            except Exception as exc:
                last_exc = exc
                if attempt >= self.max_retries:
                    break

        ms = int((time.perf_counter() - t0) * 1000)
        msg = str(last_exc) if last_exc else "Unknown tool failure."
        return ToolExecutionRecord(
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            status="failed",
            execution_time_ms=ms,
            sanitised_input=safe_in,
            output_summary={"error": msg[:200]},
            raw_result={"error": msg},
            error_message=msg,
        )
