"""Central Gemini-powered Agentic AI Companion for NiveshSetu AI.

Pipeline:
User message -> Safety validation -> Language processing -> Gemini intent understanding
-> Tool selection (official google-genai function calling) -> Validated Python tool execution
-> Result validation -> Gemini educational explanation -> Sarvam localisation/speech
-> Structured response with typed UI components.

No RAG, no vector databases, no custom ML training, no LangChain.
"""

from dataclasses import dataclass, field
import json
import re
from typing import Any, Callable, Iterator
from app.ai.context_manager import AgentContext, ContextManager
from app.ai.conversation_manager import ConversationManager
from app.ai.gemini_client import GeminiClient, GeminiToolCall, get_gemini_client
from app.ai.language_pipeline import LanguagePipeline
from app.ai.response_builder import (
    AgentChatResponse,
    ToolCallSummarySchema,
    make_component,
    normalize_tool_components,
)
from app.ai.safety_validator import (
    validate_components_safe,
    validate_output_text,
    validate_user_input,
)
from app.ai.sarvam_client import SarvamClient, get_sarvam_client
from app.ai.system_prompt import build_system_instruction
from app.ai.tool_executor import ToolExecutionRecord, ToolExecutor
from app.ai.tool_registry import AgentToolRegistry
from app.config import get_settings
from app.core.safety_rules import STANDARD_DISCLAIMERS
from app.database.storage import StorageService

_SIMULATION_TOOLS = {
    "simulate_job_loss",
    "simulate_medical_emergency",
    "simulate_inflation",
    "simulate_salary_reduction",
    "simulate_financial_emergency",
    "compare_emergency_scenarios",
    "simulate_market_crash",
    "simulate_market_paths",
    "evaluate_panic_decision",
    "compare_parallel_lives",
    "simulate_return_scenarios",
    "start_life_simulation",
    "apply_financial_decision",
    "apply_life_decision",
    "calculate_goal_cost",
    "calculate_required_contribution",
    "compare_goal_scenarios",
    "simulate_goal_plan",
}

_NUMBER_EXTRACT_RE = re.compile(r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|lakh|lakhs|l|cr|crore)?", re.IGNORECASE)
_PERCENT_EXTRACT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_MONTHS_EXTRACT_RE = re.compile(r"\b(one|two|three|four|five|six|twelve|\d+)\s*[- ]?\s*months?\b", re.IGNORECASE)
_YEARS_EXTRACT_RE = re.compile(r"\b(one|two|three|four|five|ten|fifteen|twenty|\d+)\s*[- ]?\s*years?\b", re.IGNORECASE)
_WORD_NUMS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20,
}


def _auto_title(message: str) -> str:
    cleaned = " ".join((message or "").strip().split())
    return (cleaned[:48] + "…") if len(cleaned) > 48 else (cleaned or "New Conversation")


def _extract_amounts(text: str) -> list[float]:
    values: list[float] = []
    for raw_num, unit in _NUMBER_EXTRACT_RE.findall(text):
        try:
            n = float(raw_num.replace(",", ""))
        except ValueError:
            continue
        u = (unit or "").lower()
        if u == "k":
            n *= 1000
        elif u in ("lakh", "lakhs", "l"):
            n *= 100000
        elif u in ("cr", "crore"):
            n *= 10000000
        if n > 0:
            values.append(n)
    return values


def _extract_duration_months(text: str, default: int = 3) -> int:
    m = _MONTHS_EXTRACT_RE.search(text)
    if not m:
        return default
    tok = m.group(1).lower()
    return _WORD_NUMS.get(tok, int(tok) if tok.isdigit() else default)


def _extract_duration_years(text: str, default: float = 5.0) -> float:
    m = _YEARS_EXTRACT_RE.search(text)
    if not m:
        return default
    tok = m.group(1).lower()
    return float(_WORD_NUMS.get(tok, int(tok) if tok.isdigit() else default))


def _extract_percent(text: str) -> float | None:
    m = _PERCENT_EXTRACT_RE.search(text)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None


@dataclass
class _TurnExecutionState:
    intent: str = "general_education"
    reply: str = ""
    components: list[dict[str, Any]] = field(default_factory=list)
    tool_records: list[ToolExecutionRecord] = field(default_factory=list)
    suggested_questions: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    is_simulation: bool = False
    active_simulation_update: dict[str, Any] | None = None
    assessment_state_update: dict[str, Any] | None = None
    used_live_gemini: bool = False


def _sse_event(event_name: str, payload: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(payload, default=str)}\n\n"


class NiveshSetuAgent:
    """Central orchestrator connecting Gemini function calling, 12 modules, and Sarvam AI."""

    def __init__(
        self,
        *,
        gemini_client: GeminiClient | None = None,
        sarvam_client: SarvamClient | None = None,
        conversation_manager: ConversationManager | None = None,
        timeout_seconds: float | None = None,
        max_rounds: int | None = None,
        max_calls: int | None = None,
        max_retries: int | None = None,
    ) -> None:
        self._gemini = gemini_client
        self._sarvam = sarvam_client
        self.conversations = conversation_manager or ConversationManager()
        self.context_mgr = ContextManager(self.conversations)
        self.timeout_seconds = timeout_seconds
        self.max_rounds = max_rounds
        self.max_calls = max_calls
        self.max_retries = max_retries

    @property
    def gemini(self) -> GeminiClient:
        return self._gemini or get_gemini_client()

    @property
    def sarvam(self) -> SarvamClient:
        return self._sarvam or get_sarvam_client()

    def _run_tool(
        self,
        executor: ToolExecutor,
        state: _TurnExecutionState,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> ToolExecutionRecord:
        preview = ToolExecutionRecord(
            tool_call_id="pending",
            tool_name=tool_name,
            status="started",
            execution_time_ms=0,
        )
        if on_event:
            on_event("tool_started", preview.to_sse_started())
        record = executor.execute_tool(tool_name, arguments)
        if on_event:
            on_event("tool_completed", record.to_sse_completed())
        state.tool_records.append(record)

        if record.status == "completed":
            if tool_name in _SIMULATION_TOOLS or record.raw_result.get("is_simulation") or record.raw_result.get("simulation"):
                state.is_simulation = True
            for comp in normalize_tool_components(tool_name, record.raw_result):
                state.components.append(comp)
            for w in record.raw_result.get("warnings") or []:
                if isinstance(w, str):
                    state.warnings.append(w)
            # Track active simulation/assessment state for follow-up continuity
            calc = record.raw_result.get("calculated_results") or {}
            if tool_name in ("start_life_simulation", "apply_financial_decision", "apply_life_decision"):
                st = calc.get("state") or calc
                sid = st.get("session_id") or calc.get("session_id")
                if sid:
                    state.active_simulation_update = {
                        "type": "life_decision",
                        "session_id": sid,
                        "current_month": st.get("current_month", 1),
                        "status": st.get("status", "active"),
                    }
            elif tool_name in ("generate_assessment", "start_financial_assessment"):
                sid = calc.get("session_id")
                if sid:
                    state.assessment_state_update = {
                        "session_id": sid,
                        "status": "in_progress",
                        "current_question_id": (calc.get("current_question") or {}).get("question_id"),
                    }
            elif tool_name in ("evaluate_answer", "submit_assessment_answer"):
                sid = calc.get("session_id")
                if sid:
                    state.assessment_state_update = {
                        "session_id": sid,
                        "status": calc.get("session_status", "in_progress"),
                        "current_question_id": (calc.get("next_question") or {}).get("question_id"),
                    }
            elif tool_name == "simulate_market_crash":
                state.active_simulation_update = {
                    "type": "investment_panic",
                    "portfolio_initial_value": (record.sanitised_input or {}).get("portfolio_initial_value", 10000),
                    "crash_percentage": (record.sanitised_input or {}).get("crash_percentage", 30),
                }
        elif record.raw_result.get("validation_error"):
            state.components.append(make_component("warning_card", {
                "title": "Invalid Input Detected",
                "severity": "warning",
                "messages": [record.error_message or "Please provide valid numerical inputs."],
            }))
        return record

    def _run_gemini_tool_loop(
        self,
        *,
        wrapped_user_message: str,
        context: AgentContext,
        registry: AgentToolRegistry,
        executor: ToolExecutor,
        language: str,
        state: _TurnExecutionState,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> bool:
        """Attempt live Gemini multi-round function calling. Returns True if completed cleanly."""
        if not self.gemini.is_live:
            return False

        settings = get_settings()
        max_rounds = self.max_rounds if self.max_rounds is not None else settings.AGENT_MAX_TOOL_ROUNDS
        system_instruction = build_system_instruction(language, context.to_prompt_summary())
        declarations = registry.get_gemini_tool_declarations()

        try:
            from google.genai import types

            contents: list[Any] = []
            # Add bounded recent history (excluding the just-appended user turn if duplicated)
            hist = context.recent_messages[:-1] if context.recent_messages else []
            for m in hist[-10:]:
                role = "model" if m.get("role") == "assistant" else "user"
                text_val = (m.get("content") or "").strip()
                if text_val:
                    contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text_val)]))
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text=wrapped_user_message)]))

            for _round in range(max_rounds):
                turn_res = self.gemini.generate_with_tools(
                    contents,
                    tool_declarations=declarations,
                    system_instruction=system_instruction,
                )
                if turn_res.error:
                    state.warnings.append("AI orchestrator experienced a temporary issue; using deterministic tool routing.")
                    return False
                if not turn_res.used_live_ai:
                    return False

                state.used_live_gemini = True
                if not turn_res.tool_calls:
                    if turn_res.text:
                        state.reply = turn_res.text
                        if state.tool_records:
                            state.intent = state.tool_records[-1].tool_name
                        return True
                    return False

                # Append model's function-call message back to conversation contents
                if turn_res.raw_content is not None:
                    contents.append(turn_res.raw_content)
                else:
                    contents.append(types.Content(
                        role="model",
                        parts=[types.Part.from_function_call(name=tc.name, args=tc.args) for tc in turn_res.tool_calls],
                    ))

                response_parts: list[Any] = []
                skipped_all = True
                for tc in turn_res.tool_calls:
                    if tc.name.startswith("save_") or tc.name == "create_financial_goal":
                        state.reply = "Please confirm this change in the goal form before saving."
                        state.components.append(make_component("action_buttons", {
                            "title":"Review goal", "buttons":[{"label":"Review goal", "action_type":"review_goal","payload":tc.args}]
                        }))
                        return True
                    rec = self._run_tool(executor, state, tc.name, tc.args, on_event=on_event)
                    if rec.status != "skipped":
                        skipped_all = False
                    response_parts.append(
                        types.Part.from_function_response(
                            name=tc.name,
                            response={"status": rec.status, "result": rec.raw_result},
                        )
                    )
                contents.append(types.Content(role="user", parts=response_parts))
                if skipped_all:
                    state.warnings.append("Loop guard stopped repeated identical tool calls.")
                    break

            # Max rounds hit — synthesise final grounded explanation if we collected tool outputs
            if state.tool_records:
                state.intent = state.tool_records[-1].tool_name
                summaries = [
                    {"tool": r.tool_name, "status": r.status, "explanation": r.raw_result.get("educational_explanation", "")}
                    for r in state.tool_records
                ]
                fallback_reply = " ".join(s["explanation"] for s in summaries if s["explanation"]).strip() or (
                    "I ran the relevant financial education tools and attached the structured results above."
                )
                state.reply = fallback_reply
                return True
            return False
        except Exception:
            state.warnings.append("AI tool-calling fallback activated; deterministic Python engine answered your request.")
            return False

    def _run_deterministic_workflow(
        self,
        *,
        message: str,
        context: AgentContext,
        executor: ToolExecutor,
        language: str,
        state: _TurnExecutionState,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        """Deterministic multi-tool orchestration covering all 12 modules & Examples A, B, C."""
        low = message.lower()
        explanations: list[str] = []

        def _add_expl(rec: ToolExecutionRecord) -> None:
            expl = rec.raw_result.get("educational_explanation")
            if isinstance(expl, str) and expl.strip():
                explanations.append(expl.strip())

        # Example C: Traditional savings preference (FD & Gold)
        if "readiness" in low:
            state.intent = "financial_readiness"
            result = self._run_tool(executor, state, "get_financial_readiness", {}, on_event=on_event)
            score = result.raw_result.get("readiness")
            if score:
                explanations.append(f"Readiness {score['readiness_score']}/100. Monthly surplus INR {score['monthly_surplus']:,.2f}. Emergency coverage {score['emergency_coverage_months']} months.")
            else:
                explanations.append("Please save a financial profile with positive income first.")
        elif "wallet" in low or "portfolio balance" in low:
            state.intent = "virtual_portfolio"
            result = self._run_tool(executor, state, "get_virtual_portfolio", {}, on_event=on_event)
            if result.status == "completed":
                wallet = result.raw_result["wallet"]
                total = sum(h["current_value"] for h in result.raw_result["holdings"])
                explanations.append(f"Virtual cash INR {wallet['virtual_cash_balance']:,.2f}. Virtual holdings INR {total:,.2f}.")
        elif "adaptive sip" in low or "my sip plan" in low:
            state.intent = "adaptive_sip"
            result = self._run_tool(executor, state, "get_adaptive_sip_plan", {}, on_event=on_event)
            plan = result.raw_result.get("plan") or result.raw_result.get("active_plan")
            explanations.append(f"Your virtual monthly target is INR {plan['target_monthly_amount']:,.2f}." if plan else "Save a virtual SIP plan in Monthly Investment Planner.")
        elif "simulation history" in low or "last simulation" in low:
            state.intent = "simulation_history"
            result = self._run_tool(executor, state, "get_simulation_history", {}, on_event=on_event)
            for sim in next((v for v in result.raw_result.values() if isinstance(v, list)), []):
                explanations.append(sim.get("title", "Simulation") + " · " + str(sim.get("created_at", ""))[:10])
            if not explanations:
                explanations.append("No saved simulations found.")
        elif "म्यूचुअल" in low and "एफडी" in low:
            state.intent = "financial_education"
            for lesson in ("LES_MUTUAL_FUNDS", "LES_FD"):
                self._run_tool(executor, state, "get_financial_lesson", {"lesson_id": lesson}, on_event=on_event)
            explanations.append("एफडी में ब्याज दर आम तौर पर पहले तय होती है। म्यूचुअल फंड का मूल्य बाज़ार के साथ बढ़ या घट सकता है। मुनाफ़े की गारंटी नहीं है।")
        elif any(k in low for k in ("cash, fd", "only trust fd", "fd and gold", "fd aur gold", "trust fd", "parallel")):
            state.intent = "parallel_financial_lives"
            r_fear = self._run_tool(executor, state, "detect_investment_fear", {"user_input": message, "preferred_language": language}, on_event=on_event)
            _add_expl(r_fear)
            r_lesson = self._run_tool(executor, state, "get_financial_lesson", {"lesson_id": "LES_FD"}, on_event=on_event)
            _add_expl(r_lesson)
            fp = context.financial_profile or {}
            r_par = self._run_tool(
                executor,
                state,
                "compare_parallel_lives",
                {
                    "initial_savings": 0 if "compare saving" in low else float(fp.get("cash_savings") or 0),
                    "monthly_contribution": (_extract_amounts(message) or [fp.get("monthly_sip") or 0])[0],
                    "duration_years": int(_extract_duration_years(message, 5)),
                },
                on_event=on_event,
            )
            _add_expl(r_par)
            state.warnings.append("Respecting traditional savings like FD and gold is completely reasonable. Comparisons are hypothetical, not pressure to invest.")
            state.suggested_questions = [
                "How does inflation affect an FD over 10 years?",
                "What if the market falls 30%?",
                "Show me the lesson on diversification",
            ]

        # Example A: Fear of mutual funds / losing money (incl. Hinglish)
        elif any(k in low for k in ("darr", "dar ", "fear", "scared", "afraid", "doob", "lose money", "nuksan")):
            state.intent = "fear_detection"
            r_fear = self._run_tool(executor, state, "detect_investment_fear", {"user_input": message, "preferred_language": language}, on_event=on_event)
            _add_expl(r_fear)
            lesson_id = "LES_MUTUAL_FUNDS" if "mutual fund" in low else "LES_RISK_RETURN"
            r_lesson = self._run_tool(executor, state, "get_financial_lesson", {"lesson_id": lesson_id}, on_event=on_event)
            _add_expl(r_lesson)
            pct = _extract_percent(message)
            amounts = _extract_amounts(message)
            if pct is not None and amounts:
                r_panic = self._run_tool(
                    executor, state, "simulate_market_crash",
                    {"portfolio_initial_value": next((v for v in amounts if v != pct), 10000), "crash_percentage": int(pct)},
                    on_event=on_event,
                )
                _add_expl(r_panic)
                if all(v==pct for v in amounts):
                    state.warnings.append("Illustrative starting portfolio: INR 10,000.")
                if "test" in low or "quiz" in low:
                    self._run_tool(executor, state, "generate_assessment", {"question_count": 5}, on_event=on_event)
            else:
                state.components.append(make_component("action_buttons", {
                    "title": "Explore Safely",
                    "buttons": [
                        {"label": "Try a 30% Market Crash Simulation", "action_type": "start_simulation", "payload": {"simulation_id": "panic_simulator", "portfolio_initial_value": 10000, "crash_percentage": 30}},
                        {"label": "Take a Quick Risk Quiz", "action_type": "run_tool", "payload": {"tool_name": "generate_assessment", "args": {"topics": ["mutual_funds", "risk_and_return"], "question_count": 3}}},
                    ],
                }))
            state.suggested_questions = [
                "Simulate a 30% market crash on ₹10,000",
                "Compare FD vs Gold vs Mutual Funds",
                "Test my understanding with a short quiz",
            ]

        # Example B: Emergency / Job loss / Medical / Salary reduction / Inflation
        elif any(k in low for k in ("unemployment", "job loss", "lose my job", "lost my job", "medical emergency", "salary cut", "salary reduction", "compare emergency")):
            state.intent = "financial_emergency"
            self._run_tool(executor, state, "get_financial_profile", {}, on_event=on_event)
            months = _extract_duration_months(message, 3)
            if "compare emergency" in low:
                rec = self._run_tool(executor, state, "compare_emergency_scenarios", {"emergency_duration_months": months}, on_event=on_event)
            elif "medical" in low:
                amounts = _extract_amounts(message)
                rec = self._run_tool(
                    executor, state, "simulate_medical_emergency",
                    {"medical_cost": amounts[0] if amounts else 50000.0, "emergency_duration_months": months},
                    on_event=on_event,
                )
            elif "salary cut" in low or "salary reduction" in low:
                pct = _extract_percent(message) or 30.0
                rec = self._run_tool(
                    executor, state, "simulate_salary_reduction",
                    {"salary_reduction_pct": pct, "emergency_duration_months": months},
                    on_event=on_event,
                )
            else:
                assumptions = {"emergency_duration_months": months}
                for field, name in [("monthly_income","salary"), ("essential_expenses","expenses"),
                                    ("emi","emi"), ("emergency_savings","emergency savings")]:
                    match = re.search(name + r"\s*(?:is|are|:)?\s*(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)", low)
                    if match:
                        assumptions[field] = float(match[1].replace(",", ""))
                if "essential_expenses" in assumptions:
                    assumptions["discretionary_expenses"] = 0
                rec = self._run_tool(executor, state, "simulate_job_loss", assumptions, on_event=on_event)
            _add_expl(rec)
            state.suggested_questions = [
                "What if I have a ₹50,000 medical emergency?",
                "How much emergency fund should I target?",
                "Compare my emergency scenarios",
            ]

        # Pure inflation simulation request
        elif "simulate inflation" in low or ("inflation" in low and any(k in low for k in ("impact", "erode", "simulate"))):
            state.intent = "financial_emergency"
            pct = _extract_percent(message) or 8.0
            rec = self._run_tool(executor, state, "simulate_inflation", {"inflation_rate_pct": pct}, on_event=on_event)
            _add_expl(rec)
            state.suggested_questions = ["Calculate my goal cost with 6% inflation", "Explain inflation simply"]

        # Market crash / Panic Simulator
        elif any(k in low for k in ("market crash", "crash", "market drop", "panic", "market paths", "fall 30", "fall 20", "drop 30", "drop 20")):
            state.intent = "investment_panic"
            pct = _extract_percent(message)
            amounts = _extract_amounts(message)
            if pct is None and not amounts and any(k in low for k in ("simulate a market crash", "simulate market crash", "run a crash")):
                # Missing-parameter elicitation!
                explanations.append(
                    "To run a realistic hypothetical market crash simulation, please tell me the virtual investment amount (e.g., ₹10,000) and the percentage drop you want to test (10%, 20%, 30%, 40%, or 50%)."
                )
                state.components.append(make_component("financial_input_form", {
                    "title": "Market Crash Drill Parameters",
                    "form_id": "panic_sim_form",
                    "action_type": "submit_form",
                    "fields": [
                        {"name": "portfolio_initial_value", "label": "Virtual Amount (INR)", "type": "number", "default": 10000},
                        {"name": "crash_percentage", "label": "Market Decline (%)", "type": "select", "options": [10, 20, 30, 40, 50], "default": 30},
                    ],
                }))
            elif "path" in low:
                rec = self._run_tool(
                    executor, state, "simulate_market_paths",
                    {"portfolio_initial_value": amounts[0] if amounts else 10000.0, "crash_percentage": pct if pct is not None else 30.0},
                    on_event=on_event,
                )
                _add_expl(rec)
            else:
                # Filter out the crash % from amounts so e.g. "30% drop on 10000" picks 10000
                valid_amt = next((a for a in amounts if pct is None or abs(a - pct) > 0.01 or a >= 100), 10000.0)
                rec = self._run_tool(
                    executor, state, "simulate_market_crash",
                    {"portfolio_initial_value": valid_amt, "crash_percentage": int(pct if pct is not None else 30)},
                    on_event=on_event,
                )
                _add_expl(rec)
            state.suggested_questions = [
                "What if I panic sell after a 30% drop?",
                "Compare fast recovery vs further decline paths",
            ]

        # Scam awareness
        elif any(k in low for k in ("scam", "fraud", "ponzi", "5% daily", "telegram tip", "whatsapp tip", "suspicious", "otp")):
            state.intent = "scam_awareness"
            if any(k in low for k in ("practice", "scenario", "quiz", "example", "test")):
                rec = self._run_tool(executor, state, "get_scam_scenario", {}, on_event=on_event)
                _add_expl(rec)
            else:
                rec = self._run_tool(executor, state, "analyse_suspicious_message", {"message_text": message}, on_event=on_event)
                _add_expl(rec)
            state.suggested_questions = [
                "Give me a fictional scam scenario to practice",
                "How do I verify an investment platform?",
            ]

        # Life decision simulator (12-month game)
        elif any(k in low for k in ("virtual financial life", "life simulation", "life game", "12-month", "12 month", "virtual life")):
            state.intent = "life_decision"
            if context.active_simulation.get("type") == "life_decision" and "restart" not in low and "new" not in low:
                explanations.append(
                    f"You already have an active Life Decision simulation at Month {context.active_simulation.get('current_month', 1)}/12. You can continue with your current scenario or start a fresh virtual life."
                )
                state.components.append(make_component("action_buttons", {
                    "title": "Resume or Restart",
                    "buttons": [
                        {"label": "Start New 12-Month Life", "action_type": "run_tool", "payload": {"tool_name": "start_life_simulation", "args": {}}},
                    ],
                }))
            else:
                rec = self._run_tool(executor, state, "start_life_simulation", {}, on_event=on_event)
                _add_expl(rec)
            state.suggested_questions = ["What happens if I lose my job for 3 months?", "Show my learning progress"]

        # Goal planning
        elif any(k in low for k in ("want to save", "goal", "target cost", "required contribution", "save for", "retirement", "house purchase", "education fund")):
            state.intent = "goal_planning"
            amounts = _extract_amounts(message)
            years = _extract_duration_years(message, 5.0)
            pct = _extract_percent(message) or 6.0
            if not amounts:
                explanations.append(
                    "I can calculate your inflation-adjusted goal cost and required monthly savings! Please share your target amount (today's cost), target timeline in years, and any existing savings."
                )
                state.components.append(make_component("financial_input_form", {
                    "title": "Financial Goal Calculator",
                    "form_id": "goal_plan_form",
                    "action_type": "submit_form",
                    "fields": [
                        {"name": "target_amount", "label": "Goal Amount Today (INR)", "type": "number", "default": 200000},
                        {"name": "target_duration_years", "label": "Years to Goal", "type": "number", "default": 5},
                        {"name": "assumed_inflation_pct", "label": "Assumed Inflation (%)", "type": "number", "default": 6},
                    ],
                }))
            elif "required" in low or "monthly" in low or "every month" in low:
                r1 = self._run_tool(
                    executor, state, "calculate_goal_cost",
                    {"target_amount": amounts[0], "assumed_inflation_pct": pct, "target_duration_years": years},
                    on_event=on_event,
                )
                _add_expl(r1)
                future_cost = (r1.raw_result.get("calculated_results") or {}).get("future_inflation_adjusted_cost", amounts[0])
                r2 = self._run_tool(
                    executor, state, "calculate_required_contribution",
                    {"future_goal_cost": future_cost, "existing_savings": amounts[1] if len(amounts) > 1 else 0.0, "hypothetical_return_pct": 8.0, "target_duration_years": years},
                    on_event=on_event,
                )
                _add_expl(r2)
            else:
                r1 = self._run_tool(
                    executor, state, "calculate_goal_cost",
                    {"target_amount": amounts[0], "assumed_inflation_pct": pct, "target_duration_years": years},
                    on_event=on_event,
                )
                _add_expl(r1)
                r2 = self._run_tool(
                    executor, state, "compare_goal_scenarios",
                    {"target_amount": amounts[0], "existing_savings": 0.0, "target_duration_years": years},
                    on_event=on_event,
                )
                _add_expl(r2)
            if amounts:
                state.components.append(make_component("action_buttons", {
                    "title": "Save this goal?", "buttons": [{"label": "Review goal", "action_type": "review_goal",
                        "payload": {"target_amount": amounts[0], "months": round(years*12)}}]
                }))
            state.suggested_questions = [
                "Calculate required monthly savings for a ₹5 lakh goal in 5 years",
                "Compare FD vs Gold vs Mutual Fund",
            ]

        # Financial insights / transactions
        elif any(k in low for k in ("transaction", "spending", "expense analysis", "insight", "round-up", "roundup", "savings ratio")):
            state.intent = "financial_insights"
            from app.database.supabase_client import DEMO_USER_ID
            demo = executor.registry.user_id == DEMO_USER_ID
            rec = self._run_tool(executor, state, "analyse_transactions", {"use_synthetic_demo": demo, "consent_given": True}, on_event=on_event)
            _add_expl(rec)
            if demo:
                state.warnings.append("Using synthetic demo transactions for illustration (no real bank data accessed without consent).")
            state.suggested_questions = ["Simulate a 3-month job loss", "Plan an emergency fund goal"]

        # Assessment / Quiz
        elif any(k in low for k in ("test my financial", "quiz", "assessment", "test me", "test my knowledge")):
            state.intent = "financial_assessment"
            rec = self._run_tool(
                executor, state, "generate_assessment",
                {"question_count": 5, "difficulty": "beginner"},
                on_event=on_event,
            )
            _add_expl(rec)
            state.suggested_questions = ["Show my learning roadmap", "Explain compounding simply"]

        # Adaptive Learning Journey
        elif any(k in low for k in ("learning path", "roadmap", "next lesson", "learning progress", "what should i learn")):
            state.intent = "adaptive_learning"
            if "progress" in low:
                rec = self._run_tool(executor, state, "get_learning_progress", {}, on_event=on_event)
            elif "next" in low:
                rec = self._run_tool(executor, state, "select_next_lesson", {}, on_event=on_event)
            else:
                rec = self._run_tool(executor, state, "generate_learning_path", {"knowledge_level": "beginner"}, on_event=on_event)
            _add_expl(rec)
            state.suggested_questions = ["Take a beginner quiz", "Teach me about emergency funds"]

        # Personalised Education / Lessons / Concepts
        elif any(k in low for k in ("lesson", "teach me", "explain ", "what is ", "compounding", "diversification", "liquidity", "sip")):
            state.intent = "financial_education"
            lesson_map = [
                ("diversification", "LES_DIVERSIFICATION"),
                ("compounding", "LES_COMPOUNDING"),
                ("emergency fund", "LES_EMERGENCY_FUND"),
                ("inflation", "LES_INFLATION"),
                ("liquidity", "LES_LIQUIDITY"),
                ("mutual fund", "LES_MUTUAL_FUNDS"),
                ("fixed deposit", "LES_FD"),
                ("gold", "LES_GOLD"),
                ("sip", "LES_SIP"),
                ("budget", "LES_BUDGETING"),
                ("risk", "LES_RISK_RETURN"),
            ]
            matched_lesson = next((lid for kw, lid in lesson_map if kw in low), "LES_SAVINGS")
            if "personalise" in low or "merchant" in low or "for me" in low:
                rec = self._run_tool(
                    executor, state, "personalise_lesson",
                    {"lesson_id": matched_lesson, "occupation": "small merchant" if "merchant" in low else None},
                    on_event=on_event,
                )
            else:
                rec = self._run_tool(executor, state, "get_financial_lesson", {"lesson_id": matched_lesson}, on_event=on_event)
            _add_expl(rec)
            if "sip" in low and "mutual fund" in low:
                _add_expl(self._run_tool(executor, state, "get_financial_lesson", {"lesson_id": "LES_SIP"}, on_event=on_event))
            if "?" in message or "faq" in low or "guaranteed" in low:
                r_faq = self._run_tool(executor, state, "get_financial_faq", {"query": message}, on_event=on_event)
                _add_expl(r_faq)
            state.suggested_questions = ["Take a quick quiz on this topic", "Compare FD vs Gold vs Mutual Fund"]

        # General / FAQ / Readiness Overview
        else:
            state.intent = "general_education"
            r_fp = self._run_tool(executor, state, "get_financial_profile", {}, on_event=on_event)
            r_faq = self._run_tool(executor, state, "get_financial_faq", {"query": message}, on_event=on_event)
            fp = r_fp.raw_result.get("financial_profile") or {}
            if fp:
                explanations.append(
                    f"I checked your saved profile (monthly income ₹{float(fp.get('monthly_income', 0)):,.0f}, "
                    f"emergency fund ₹{float(fp.get('emergency_fund', 0)):,.0f}). "
                    "I can run virtual simulations for emergencies, market crashes, FD vs Gold vs Mutual Funds, goals, scams, or start a personalised learning roadmap."
                )
            else:
                _add_expl(r_faq)
            state.components.append(make_component("action_buttons", {
                "title": "Quick Actions",
                "buttons": [
                    {"label": "Simulate 3-Month Job Loss", "action_type": "run_tool", "payload": {"tool_name": "simulate_job_loss", "args": {"emergency_duration_months": 3}}},
                    {"label": "Compare FD vs Gold vs Mutual Fund", "action_type": "run_tool", "payload": {"tool_name": "compare_parallel_lives", "args": {"duration_years": 5}}},
                    {"label": "Try 30% Market Crash Drill", "action_type": "run_tool", "payload": {"tool_name": "simulate_market_crash", "args": {"portfolio_initial_value": 10000, "crash_percentage": 30}}},
                ],
            }))
            state.suggested_questions = [
                "Mujhe mutual fund mein paisa lagane se darr lagta hai.",
                "What happens if I lose my job for three months?",
                "I only trust FD and gold.",
            ]

        state.reply = "\n\n".join(explanations).strip() or (
            "I am NiveshSetu AI, your financial education and virtual simulation companion. How can I help you learn safely today?"
        )

    def _prepare_and_execute(
        self,
        *,
        user_id: str,
        message: str,
        conversation_id: str | None,
        language: str,
        client_message_id: str | None,
        message_type: str,
        audio_storage_path: str | None,
        on_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> tuple[AgentChatResponse, bool]:
        """Run full turn pipeline and return (response_model, is_deduplicated)."""
        safety_in = validate_user_input(message)
        lang_pipe = LanguagePipeline(self.sarvam)
        lang_ctx = lang_pipe.prepare_text_input(safety_in.safe_text, language)
        eff_lang = lang_ctx.effective_language

        if conversation_id:
            conv = self.conversations.get_conversation(conversation_id, user_id)
        else:
            conv = self.conversations.create_conversation(
                user_id,
                title=_auto_title(safety_in.safe_text),
                language=eff_lang,
            )
            conversation_id = conv["id"]

        # Deduplication check
        if client_message_id:
            prev_user, prev_asst = self.conversations.find_deduplicated_reply(
                conversation_id, user_id, client_message_id
            )
            if prev_asst is not None:
                resp = AgentChatResponse(
                    conversation_id=conversation_id,
                    message_id=prev_asst["id"],
                    language=prev_asst.get("language", eff_lang),
                    intent=prev_asst.get("intent") or "general_education",
                    message=prev_asst.get("content", ""),
                    components=prev_asst.get("components") or [],
                    tool_calls=[
                        ToolCallSummarySchema(**tc) if isinstance(tc, dict) and "name" in tc and "status" in tc
                        else ToolCallSummarySchema(name=str(tc), status="completed")
                        for tc in (prev_asst.get("tool_calls") or [])
                    ],
                    suggested_questions=prev_asst.get("suggested_questions") or [],
                    warnings=prev_asst.get("warnings") or [],
                    simulation=bool(prev_asst.get("simulation")),
                    conversation=conv,
                    user_message=prev_user,
                    assistant_message=prev_asst,
                    tool_calls_recorded=len(prev_asst.get("tool_calls") or []),
                    deduplicated=True,
                )
                return resp, True

        user_msg = self.conversations.append_message(
            conversation_id=conversation_id,
            user_id=user_id,
            role="user",
            content=safety_in.safe_text,
            original_text=safety_in.safe_text,
            language=eff_lang,
            message_type=message_type,
            audio_storage_path=audio_storage_path,
            client_message_id=client_message_id,
            status="completed",
        )

        state = _TurnExecutionState()
        state.warnings.append(STANDARD_DISCLAIMERS["virtual_only"])
        state.warnings.extend(safety_in.warnings)
        state.warnings.extend(lang_ctx.warnings)

        if safety_in.refusal_required:
            state.intent = "safety_refusal"
            state.reply = safety_in.refusal_message
            state.components.append(make_component("warning_card", {
                "title": "Educational Companion Only",
                "severity": "info",
                "messages": [safety_in.refusal_message],
            }))
            state.suggested_questions = [
                "Simulate a 30% market crash virtually",
                "Learn how mutual funds and risk work",
            ]
        else:
            context = self.context_mgr.build_context(
                user_id=user_id,
                conversation_id=conversation_id,
                language=eff_lang,
            )
            registry = AgentToolRegistry(user_id=user_id, conversation_id=conversation_id)
            executor = ToolExecutor(
                registry,
                max_rounds=self.max_rounds,
                max_calls=self.max_calls,
                timeout_seconds=self.timeout_seconds,
                max_retries=self.max_retries,
            )
            if on_event:
                on_event("message_start", {"conversation_id": conversation_id, "language": eff_lang})

            completed_live = self._run_gemini_tool_loop(
                wrapped_user_message=safety_in.wrapped_for_llm,
                context=context,
                registry=registry,
                executor=executor,
                language=eff_lang,
                state=state,
                on_event=on_event,
            )
            if not completed_live and state.tool_records and self.gemini.is_live:
                state.reply = "Gemini stopped after tool execution. Review the calculated results below."
                state.warnings.append("AI response incomplete. Tools were not repeated.")
                completed_live = True
            if not completed_live:
                self._run_deterministic_workflow(
                    message=safety_in.safe_text,
                    context=context,
                    executor=executor,
                    language=eff_lang,
                    state=state,
                    on_event=on_event,
                )

            if safety_in.advisory_guardrail:
                state.reply = (
                    "I cannot recommend specific stocks, funds, or promise guaranteed returns. "
                    "I can help you understand risk, diversification, and simulate outcomes safely.\n\n"
                    + state.reply
                )

        if not state.used_live_gemini and not safety_in.refusal_required:
            state.warnings.append("Local deterministic routing · no Gemini response")
        # Output safety validation & secret redaction
        clean_reply, out_warns = validate_output_text(state.reply)
        state.warnings.extend(out_warns)

        # Selective Sarvam localisation (never alters numbers)
        loc = lang_pipe.localise_output(clean_reply, target_language=eff_lang, source_language="en")
        state.warnings.extend(loc.warnings)
        final_reply = loc.text
        safe_components = validate_components_safe(state.components)
        dedup_warnings = list(dict.fromkeys(state.warnings))
        tool_summaries = [rec.to_summary() for rec in state.tool_records]

        asst_msg = self.conversations.append_message(
            conversation_id=conversation_id,
            user_id=user_id,
            role="assistant",
            content=final_reply,
            original_text=clean_reply,
            translated_text=loc.translated_text,
            language=eff_lang,
            intent=state.intent,
            message_type="simulation" if state.is_simulation else "interactive",
            components=safe_components,
            tool_calls=tool_summaries,
            suggested_questions=state.suggested_questions,
            warnings=dedup_warnings,
            simulation=state.is_simulation,
            client_message_id=client_message_id,
            status="completed",
        )

        for rec in state.tool_records:
            self.conversations.record_tool_summary(
                conversation_id=conversation_id,
                user_id=user_id,
                message_id=asst_msg["id"],
                tool_call_id=rec.tool_call_id,
                tool_name=rec.tool_name,
                status=rec.status,
                execution_time_ms=rec.execution_time_ms,
                input_parameters=rec.sanitised_input,
                output_summary=rec.output_summary,
                feature_type=state.intent,
                error_message=rec.error_message,
            )

        updated_conv = self.conversations.update_session_state(
            conversation_id,
            user_id,
            preferred_language=eff_lang,
            active_feature=state.intent,
            context_summary=f"Latest topic: {state.intent}. Tools: " + ", ".join(r.tool_name for r in state.tool_records),
            active_simulation=state.active_simulation_update,
            assessment_state=state.assessment_state_update,
        )

        resp = AgentChatResponse(
            conversation_id=conversation_id,
            message_id=asst_msg["id"],
            language=eff_lang,
            intent=state.intent,
            message=final_reply,
            components=safe_components,
            tool_calls=[ToolCallSummarySchema(**s) for s in tool_summaries],
            suggested_questions=state.suggested_questions,
            warnings=dedup_warnings,
            simulation=state.is_simulation,
            conversation=updated_conv,
            user_message=user_msg,
            assistant_message=asst_msg,
            tool_calls_recorded=len(state.tool_records),
            used_live_gemini=state.used_live_gemini,
            deduplicated=False,
        )
        return resp, False

    def run_turn(
        self,
        *,
        user_id: str,
        message: str,
        conversation_id: str | None = None,
        language: str = "en",
        client_message_id: str | None = None,
        message_type: str = "text",
        audio_storage_path: str | None = None,
    ) -> dict[str, Any]:
        resp, _ = self._prepare_and_execute(
            user_id=user_id,
            message=message,
            conversation_id=conversation_id,
            language=language,
            client_message_id=client_message_id,
            message_type=message_type,
            audio_storage_path=audio_storage_path,
        )
        return resp.model_dump()

    def stream_turn(
        self,
        *,
        user_id: str,
        message: str,
        conversation_id: str | None = None,
        language: str = "en",
        client_message_id: str | None = None,
    ) -> Iterator[str]:
        """Yield SSE events: message_start, tool_started, tool_completed, text_delta, component, warning, message_complete, error."""
        emitted: list[tuple[str, dict[str, Any]]] = []

        def _collect(ev_name: str, payload: dict[str, Any]) -> None:
            emitted.append((ev_name, payload))

        try:
            resp, _ = self._prepare_and_execute(
                user_id=user_id,
                message=message,
                conversation_id=conversation_id,
                language=language,
                client_message_id=client_message_id,
                message_type="text",
                audio_storage_path=None,
                on_event=_collect,
            )
            # If refusal/dedup skipped message_start callback, emit it first
            if not emitted or emitted[0][0] != "message_start":
                yield _sse_event("message_start", {
                    "conversation_id": resp.conversation_id,
                    "message_id": resp.message_id,
                    "language": resp.language,
                })
            else:
                _, start_payload = emitted.pop(0)
                start_payload["message_id"] = resp.message_id
                yield _sse_event("message_start", start_payload)

            for ev_name, payload in emitted:
                yield _sse_event(ev_name, payload)

            words = resp.message.split()
            for i in range(0, max(len(words), 1), 8):
                chunk = " ".join(words[i : i + 8])
                yield _sse_event("text_delta", {"text": chunk + (" " if i + 8 < len(words) else "")})

            for comp in resp.components:
                yield _sse_event("component", comp)

            for warn in resp.warnings:
                yield _sse_event("warning", {"message": warn})

            yield _sse_event("message_complete", resp.model_dump())
        except Exception as exc:
            yield _sse_event("error", {"error": "Chat failed. Check your connection and sign-in."})

    def handle_action(
        self,
        *,
        user_id: str,
        conversation_id: str,
        action_type: str,
        action_payload: dict[str, Any],
        client_message_id: str | None = None,
    ) -> dict[str, Any]:
        """Handle structured interactive UI actions cleanly via validated Python tools."""
        conv = self.conversations.get_conversation(conversation_id, user_id)
        lang = conv.get("preferred_language") or "en"
        if client_message_id:
            prior, answer = self.conversations.find_deduplicated_reply(conversation_id,user_id,client_message_id)
            if answer:
                return AgentChatResponse(conversation_id=conversation_id, message_id=answer["id"],
                    language=lang,intent=answer.get("intent") or "action",message=answer["content"],
                    components=answer["components"],deduplicated=True).model_dump()

        direct_tool_map: dict[str, tuple[str, dict[str, Any]]] = {}
        if action_type == "run_tool" and str(action_payload.get("tool_name", "")).startswith("save_"):
            from app.core.exceptions import InvalidInputError
            raise InvalidInputError("Use the profile or dashboard to confirm changes.")
        if action_type == "run_tool" and action_payload.get("tool_name"):
            direct_tool_map["target"] = (str(action_payload["tool_name"]), dict(action_payload.get("args") or {}))
        elif action_type == "apply_life_decision":
            sid = action_payload.get("session_id") or (conv.get("active_simulation") or {}).get("session_id")
            direct_tool_map["target"] = ("apply_financial_decision", {
                "session_id": sid,
                "option_id": action_payload.get("decision_id"),
                "idempotency_key": client_message_id,
            })
        elif action_type == "submit_quiz_answer":
            sid = action_payload.get("session_id") or (conv.get("assessment_state") or {}).get("session_id")
            direct_tool_map["target"] = ("evaluate_answer", {
                "session_id": sid,
                "question_id": action_payload.get("question_id"),
                "user_answer": action_payload.get("user_answer"),
            })
        elif action_type == "evaluate_panic_decision":
            sim = conv.get("active_simulation") or {}
            direct_tool_map["target"] = ("evaluate_panic_decision", {
                "portfolio_initial_value": action_payload.get("portfolio_initial_value", sim.get("portfolio_initial_value", 10000)),
                "crash_percentage": action_payload.get("crash_percentage", sim.get("crash_percentage", 30)),
                "decision": action_payload.get("decision", "continue_holding"),
            })
        elif action_type == "start_lesson":
            direct_tool_map["target"] = ("get_financial_lesson", {"lesson_id": action_payload.get("lesson_id", "savings")})
        elif action_type == "start_simulation":
            sim_id = action_payload.get("simulation_id", "")
            if "panic" in sim_id:
                direct_tool_map["target"] = ("simulate_market_crash", {
                    "portfolio_initial_value": action_payload.get("portfolio_initial_value", 10000),
                    "crash_percentage": action_payload.get("crash_percentage", 30),
                })
            elif "emergency" in sim_id:
                direct_tool_map["target"] = ("simulate_job_loss", {"emergency_duration_months": action_payload.get("months", 3)})
            elif "parallel" in sim_id:
                direct_tool_map["target"] = ("compare_parallel_lives", {"duration_years": action_payload.get("years", 5)})
            elif "life" in sim_id:
                direct_tool_map["target"] = ("start_life_simulation", {})
        elif action_type == "submit_form":
            form_id = action_payload.get("form_id", "")
            values = dict(action_payload.get("values") or {})
            if "panic" in form_id:
                direct_tool_map["target"] = ("simulate_market_crash", values)
            elif "goal" in form_id:
                direct_tool_map["target"] = ("calculate_goal_cost", values)

        if "target" not in direct_tool_map:
            prompt_text = f"Action selected: {action_type} ({action_payload.get('label', '')})"
            return self.run_turn(
                user_id=user_id,
                conversation_id=conversation_id,
                message=prompt_text,
                language=lang,
                client_message_id=client_message_id,
            )

        tool_name, args = direct_tool_map["target"]
        user_msg = self.conversations.append_message(
            conversation_id=conversation_id,
            user_id=user_id,
            role="user",
            content=f"[Action] {action_type}: {tool_name}",
            language=lang,
            message_type="action",
            client_message_id=client_message_id,
        )
        registry = AgentToolRegistry(user_id=user_id, conversation_id=conversation_id)
        executor = ToolExecutor(
            registry,
            max_rounds=self.max_rounds,
            max_calls=self.max_calls,
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
        )
        state = _TurnExecutionState(intent=tool_name)
        state.warnings.append(STANDARD_DISCLAIMERS["virtual_only"])
        rec = self._run_tool(executor, state, tool_name, args)
        expl = rec.raw_result.get("educational_explanation") or (
            rec.error_message if rec.status != "completed" else f"Completed {tool_name}."
        )
        clean_reply, out_warns = validate_output_text(str(expl))
        state.warnings.extend(out_warns)
        safe_components = validate_components_safe(state.components)
        dedup_warnings = list(dict.fromkeys(state.warnings))
        tool_summaries = [rec.to_summary()]

        asst_msg = self.conversations.append_message(
            conversation_id=conversation_id,
            user_id=user_id,
            role="assistant",
            content=clean_reply,
            original_text=clean_reply,
            language=lang,
            intent=tool_name,
            message_type="simulation" if state.is_simulation else "interactive",
            components=safe_components,
            tool_calls=tool_summaries,
            warnings=dedup_warnings,
            simulation=state.is_simulation,
            client_message_id=client_message_id,
        )
        self.conversations.record_tool_summary(
            conversation_id=conversation_id,
            user_id=user_id,
            message_id=asst_msg["id"],
            tool_call_id=rec.tool_call_id,
            tool_name=rec.tool_name,
            status=rec.status,
            execution_time_ms=rec.execution_time_ms,
            input_parameters=rec.sanitised_input,
            output_summary=rec.output_summary,
            feature_type=tool_name,
            error_message=rec.error_message,
        )
        updated_conv = self.conversations.update_session_state(
            conversation_id,
            user_id,
            active_feature=tool_name,
            active_simulation=state.active_simulation_update,
            assessment_state=state.assessment_state_update,
        )
        return AgentChatResponse(
            conversation_id=conversation_id,
            message_id=asst_msg["id"],
            language=lang,
            intent=tool_name,
            message=clean_reply,
            components=safe_components,
            tool_calls=[ToolCallSummarySchema(**s) for s in tool_summaries],
            warnings=dedup_warnings,
            simulation=state.is_simulation,
            conversation=updated_conv,
            user_message=user_msg,
            assistant_message=asst_msg,
            tool_calls_recorded=1,
            deduplicated=False,
        ).model_dump()

    def handle_voice_turn(
        self,
        *,
        user_id: str,
        audio_bytes: bytes,
        filename: str,
        content_type: str,
        conversation_id: str | None = None,
        language: str = "hi",
    ) -> dict[str, Any]:
        """Voice pipeline: Sarvam STT -> Central Agent -> Sarvam TTS -> private Storage signed URL."""
        settings = get_settings()
        lang_pipe = LanguagePipeline(self.sarvam)
        storage = StorageService()

        if conversation_id:
            conv = self.conversations.get_conversation(conversation_id, user_id)
        else:
            conv = self.conversations.create_conversation(user_id, title="Voice Conversation", language=language)
            conversation_id = conv["id"]

        audio_path = None
        if settings.VOICE_RETENTION_ENABLED and audio_bytes:
            try:
                uploaded = storage.upload_bytes(
                    bucket="voice-recordings",
                    user_id=user_id,
                    conversation_id=conversation_id,
                    filename=filename,
                    content_type=content_type,
                    data=audio_bytes,
                )
                audio_path = uploaded["path"]
            except Exception:
                audio_path = None

        stt = lang_pipe.transcribe_voice(
            audio_bytes,
            filename=filename,
            content_type=content_type,
            language=language,
        )
        voice_warnings = list(stt.warnings)
        transcript = stt.transcript if stt.ok else ""
        if not transcript:
            # Text-only graceful fallback without failing the HTTP request
            return {
                "conversation_id": conversation_id,
                "message_id": "",
                "language": language,
                "intent": "voice_fallback",
                "message": voice_warnings[0] if voice_warnings else "Please type your question in text.",
                "transcript": "",
                "audio_signed_url": None,
                "voice_retention_enabled": settings.VOICE_RETENTION_ENABLED,
                "provider_mode": stt.provider_mode,
                "components": [],
                "tool_calls": [],
                "suggested_questions": [],
                "warnings": voice_warnings,
                "simulation": False,
                "assistant_message": None,
            }

        turn = self.run_turn(
            user_id=user_id,
            conversation_id=conversation_id,
            message=transcript,
            language=language,
            message_type="voice",
            audio_storage_path=audio_path,
        )

        tts = lang_pipe.synthesise_voice(turn["message"], language=language)
        voice_warnings.extend(tts.warnings)
        signed_url = None
        if tts.audio_bytes:
            try:
                out_meta = storage.upload_bytes(
                    bucket="generated-audio",
                    user_id=user_id,
                    conversation_id=conversation_id,
                    filename="reply.wav",
                    content_type=tts.content_type,
                    data=tts.audio_bytes,
                )
                signed_url = storage.create_signed_url(
                    bucket="generated-audio",
                    path=out_meta["path"],
                    actor_id=user_id,
                )
                self.conversations.update_message_audio_path(turn["message_id"], user_id, out_meta["path"])
                if turn.get("assistant_message"):
                    turn["assistant_message"]["audio_storage_path"] = out_meta["path"]
            except Exception:
                voice_warnings.append("Generated audio could not be stored; text response returned.")

        turn["warnings"] = list(dict.fromkeys([*(turn.get("warnings") or []), *voice_warnings]))
        return {
            **turn,
            "transcript": transcript,
            "audio_signed_url": signed_url,
            "voice_retention_enabled": settings.VOICE_RETENTION_ENABLED,
            "provider_mode": stt.provider_mode,
        }
