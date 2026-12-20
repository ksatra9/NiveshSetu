"""Google Gemini client wrapper using the official google-genai SDK.

Strictly used for educational explanation, personalisation, Hinglish phrasing,
and structured classification. Never computes financial figures independently.
"""

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
import json
import logging
from typing import Any, Callable, TypeVar
from pydantic import BaseModel
from app.config import get_settings
from app.core.exceptions import ExternalAIServiceError

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


@dataclass
class GeminiToolCall:
    """Validated representation of a function call requested by Gemini."""

    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass
class GeminiToolTurnResult:
    """Result from a single Gemini function-calling generation round."""

    text: str = ""
    tool_calls: list[GeminiToolCall] = field(default_factory=list)
    used_live_ai: bool = False
    raw_content: Any = None
    error: str | None = None

BASE_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI, a calm, empathetic financial education assistant for first-time "
    "Indian investors, salaried employees, small merchants, freelancers, and traditional FD/gold savers. "
    "Strict rules: "
    "1) Never invent or recalculate financial numbers; only explain figures explicitly provided to you. "
    "2) Never recommend specific stocks, mutual fund schemes, crypto, or securities to buy or sell. "
    "3) Never promise or imply guaranteed returns for market-linked investments or gold. "
    "4) Remind users that simulations are virtual and educational only. "
    "5) Use plain, jargon-free language suited to the user's knowledge level and requested language."
)


class GeminiClient:
    """Wrapper around google-genai with demo-mode deterministic fallback."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        demo_mode: bool | None = None,
    ) -> None:
        settings = get_settings()
        self.api_key = settings.GEMINI_API_KEY if api_key is None else api_key
        self.model = settings.GEMINI_MODEL if model is None else model
        self.demo_mode = (settings.DEMO_MODE and not settings.LIVE_AI) if demo_mode is None else demo_mode
        self._sdk_client: Any = None

    @property
    def is_live(self) -> bool:
        """True only when an API key is configured and demo mode is disabled."""
        return bool(self.api_key) and not self.demo_mode

    def _get_client(self) -> Any:
        if self._sdk_client is None:
            from google import genai

            self._sdk_client = genai.Client(api_key=self.api_key, http_options={"timeout": int(get_settings().GEMINI_TIMEOUT_SECONDS*1000)})
        return self._sdk_client

    def generate_structured(
        self,
        prompt: str,
        response_schema: type[T],
        *,
        fallback_factory: Callable[[], T],
        system_instruction: str = BASE_SYSTEM_INSTRUCTION,
    ) -> tuple[T, bool]:
        """Generate a validated Pydantic structured output via Gemini.

        Returns (parsed_model, used_live_ai).
        """
        if not self.is_live:
            return fallback_factory(), False

        try:
            from google.genai import types

            client = self._get_client()
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=response_schema,
                    system_instruction=system_instruction,
                ),
            )
            parsed = getattr(response, "parsed", None)
            if isinstance(parsed, response_schema):
                return parsed, True
            if parsed is not None:
                return response_schema.model_validate(parsed), True
            raw_text = getattr(response, "text", "") or ""
            return response_schema.model_validate(json.loads(raw_text)), True
        except Exception as exc:
            logger.warning("Gemini structured call failed, using fallback: %s", type(exc).__name__)
            if self.demo_mode:
                return fallback_factory(), False
            raise ExternalAIServiceError(f"Gemini structured output failed: {type(exc).__name__}") from exc

    def generate_explanation(
        self,
        prompt: str,
        *,
        fallback_text: str,
        system_instruction: str = BASE_SYSTEM_INSTRUCTION,
    ) -> tuple[str, bool]:
        """Generate a plain-language educational explanation via Gemini.

        Returns (explanation_text, used_live_ai).
        """
        if not self.is_live:
            return fallback_text, False

        try:
            from google.genai import types

            client = self._get_client()
            response = client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                ),
            )
            text = (getattr(response, "text", "") or "").strip()
            return (text or fallback_text), bool(text)
        except Exception as exc:
            logger.warning("Gemini explanation call failed, using fallback: %s", type(exc).__name__)
            if self.demo_mode:
                return fallback_text, False
            raise ExternalAIServiceError(f"Gemini explanation failed: {type(exc).__name__}") from exc

    def generate_with_tools(
        self,
        contents: list[Any] | str,
        *,
        tool_declarations: list[Any],
        system_instruction: str = BASE_SYSTEM_INSTRUCTION,
        timeout_seconds: float | None = None,
    ) -> GeminiToolTurnResult:
        """Execute one Gemini function-calling round using the official google-genai SDK."""
        if not self.is_live:
            return GeminiToolTurnResult(text="", tool_calls=[], used_live_ai=False)

        timeout = timeout_seconds or get_settings().GEMINI_TIMEOUT_SECONDS

        def _invoke() -> Any:
            from google.genai import types

            client = self._get_client()
            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                tools=[types.Tool(function_declarations=tool_declarations)] if tool_declarations else None,
            )
            return client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )

        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                response = pool.submit(_invoke).result(timeout=timeout)
            calls: list[GeminiToolCall] = []
            raw_calls = getattr(response, "function_calls", None) or []
            for fc in raw_calls:
                name = getattr(fc, "name", "")
                args = getattr(fc, "args", None) or {}
                if hasattr(args, "items"):
                    args_dict = dict(args.items())
                else:
                    args_dict = dict(args) if isinstance(args, dict) else {}
                if name:
                    calls.append(GeminiToolCall(name=name, args=args_dict))
            text = ""
            # Avoid SDK warning when a response carries function_call parts
            if not calls:
                text = (getattr(response, "text", "") or "").strip()
            raw_content = None
            candidates = getattr(response, "candidates", None) or []
            if candidates:
                raw_content = getattr(candidates[0], "content", None)
            return GeminiToolTurnResult(
                text=text,
                tool_calls=calls,
                used_live_ai=True,
                raw_content=raw_content,
            )
        except FuturesTimeoutError:
            logger.warning("Gemini tool-calling round timed out after %ss", timeout)
            return GeminiToolTurnResult(
                text="",
                tool_calls=[],
                used_live_ai=False,
                error=f"Gemini request timed out after {timeout}s.",
            )
        except Exception as exc:
            logger.warning("Gemini tool-calling round failed: %s", type(exc).__name__)
            return GeminiToolTurnResult(
                text="",
                tool_calls=[],
                used_live_ai=False,
                error=f"Gemini tool call failed: {type(exc).__name__}",
            )


_active_gemini_client: GeminiClient | None = None


def get_gemini_client() -> GeminiClient:
    """Return the active GeminiClient instance (injectable in tests)."""
    global _active_gemini_client
    if _active_gemini_client is None:
        _active_gemini_client = GeminiClient()
    return _active_gemini_client


def set_gemini_client(client: GeminiClient | None) -> None:
    """Override or reset the active GeminiClient instance."""
    global _active_gemini_client
    _active_gemini_client = client
