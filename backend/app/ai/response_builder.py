"""Typed chatbot component schemas and unified AgentChatResponse contract builder."""

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, model_validator
from app.ai.safety_validator import redact_sensitive_fields, validate_components_safe

COMPONENT_TYPES = (
    "text",
    "metric_card",
    "line_chart",
    "bar_chart",
    "comparison_table",
    "scenario_card",
    "quiz_card",
    "progress_card",
    "financial_input_form",
    "action_buttons",
    "warning_card",
)


class _SafeComponentBase(BaseModel):
    @model_validator(mode="after")
    def _ensure_safe(self) -> "_SafeComponentBase":
        validate_components_safe([self.model_dump()])
        return self


class TextComponent(_SafeComponentBase):
    type: Literal["text"] = "text"
    data: dict[str, Any] = Field(default_factory=dict)


class MetricCardComponent(_SafeComponentBase):
    type: Literal["metric_card"] = "metric_card"
    data: dict[str, Any] = Field(default_factory=dict)


class LineChartComponent(_SafeComponentBase):
    type: Literal["line_chart"] = "line_chart"
    data: dict[str, Any] = Field(default_factory=dict)


class BarChartComponent(_SafeComponentBase):
    type: Literal["bar_chart"] = "bar_chart"
    data: dict[str, Any] = Field(default_factory=dict)


class ComparisonTableComponent(_SafeComponentBase):
    type: Literal["comparison_table"] = "comparison_table"
    data: dict[str, Any] = Field(default_factory=dict)


class ScenarioCardComponent(_SafeComponentBase):
    type: Literal["scenario_card"] = "scenario_card"
    data: dict[str, Any] = Field(default_factory=dict)


class QuizCardComponent(_SafeComponentBase):
    type: Literal["quiz_card"] = "quiz_card"
    data: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _strip_answer_key(self) -> "QuizCardComponent":
        for secret_k in ("correct_answer", "answer_key", "expected_answer"):
            self.data.pop(secret_k, None)
        return self


class ProgressCardComponent(_SafeComponentBase):
    type: Literal["progress_card"] = "progress_card"
    data: dict[str, Any] = Field(default_factory=dict)


class FinancialInputFormComponent(_SafeComponentBase):
    type: Literal["financial_input_form"] = "financial_input_form"
    data: dict[str, Any] = Field(default_factory=dict)


class ActionButtonsComponent(_SafeComponentBase):
    type: Literal["action_buttons"] = "action_buttons"
    data: dict[str, Any] = Field(default_factory=dict)


class WarningCardComponent(_SafeComponentBase):
    type: Literal["warning_card"] = "warning_card"
    data: dict[str, Any] = Field(default_factory=dict)


class ToolCallSummarySchema(BaseModel):
    name: str
    status: Literal["completed", "failed", "skipped"]
    execution_time_ms: int = 0


class AgentChatResponse(BaseModel):
    conversation_id: str
    message_id: str
    language: str
    intent: str
    message: str
    components: list[dict[str, Any]] = Field(default_factory=list)
    tool_calls: list[ToolCallSummarySchema] = Field(default_factory=list)
    suggested_questions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    simulation: bool = False
    # Backward-compatible fields consumed by legacy chat clients & tests
    conversation: Optional[dict[str, Any]] = None
    user_message: Optional[dict[str, Any]] = None
    assistant_message: Optional[dict[str, Any]] = None
    tool_calls_recorded: int = 0
    deduplicated: bool = False
    used_live_gemini: bool = False


def make_component(comp_type: str, data: dict[str, Any]) -> dict[str, Any]:
    """Construct a validated, XSS-safe typed UI component dictionary."""
    safe_data = redact_sensitive_fields(data)
    schema_map = {
        "text": TextComponent,
        "metric_card": MetricCardComponent,
        "line_chart": LineChartComponent,
        "bar_chart": BarChartComponent,
        "comparison_table": ComparisonTableComponent,
        "scenario_card": ScenarioCardComponent,
        "quiz_card": QuizCardComponent,
        "progress_card": ProgressCardComponent,
        "financial_input_form": FinancialInputFormComponent,
        "action_buttons": ActionButtonsComponent,
        "warning_card": WarningCardComponent,
    }
    model_cls = schema_map.get(comp_type, TextComponent)
    comp = model_cls(type=comp_type if comp_type in schema_map else "text", data=safe_data)
    return comp.model_dump()


def _extract_chart_component(chart_data: dict[str, Any], default_title: str) -> dict[str, Any] | None:
    if not isinstance(chart_data, dict) or not chart_data:
        return None
    if "series" in chart_data and isinstance(chart_data.get("series"), list):
        return make_component("line_chart", {
            "title": chart_data.get("title") or default_title,
            "x_label": chart_data.get("x_label", "Month"),
            "y_label": chart_data.get("y_label", "INR"),
            "labels": chart_data.get("labels") or chart_data.get("months") or [],
            "series": chart_data.get("series", []),
        })
    if "series" in chart_data and isinstance(chart_data.get("series"), dict):
        return make_component("line_chart", {
            "title": chart_data.get("title") or default_title,
            "x_label": chart_data.get("x_label", "Period"),
            "y_label": chart_data.get("y_label", "INR"),
            "labels": chart_data.get("labels") or chart_data.get("months") or [],
            "series": [
                {"name": str(k).replace("_", " ").title(), "values": v}
                for k, v in chart_data["series"].items()
            ],
        })
    # Emergency 3-timeline shape
    if any(k in chart_data for k in ("normal_timeline", "unchanged_sip_timeline", "paused_sip_timeline")):
        t0 = chart_data.get("normal_timeline") or []
        labels = [pt.get("month", idx + 1) for idx, pt in enumerate(t0)]
        series = []
        for key, label in (
            ("normal_timeline", "Normal Situation"),
            ("unchanged_sip_timeline", "Emergency (Unchanged SIP)"),
            ("paused_sip_timeline", "Emergency (Paused SIP)"),
        ):
            pts = chart_data.get(key) or []
            if pts:
                series.append({
                    "name": label,
                    "values": [p.get("ending_cash_balance", p.get("cash_balance", 0)) for p in pts],
                })
        return make_component("line_chart", {
            "title": default_title,
            "x_label": "Month",
            "y_label": "Cash Balance (INR)",
            "labels": labels,
            "series": series,
        })
    # Panic paths shape
    if "paths" in chart_data and isinstance(chart_data.get("paths"), dict):
        series = []
        labels: list[Any] = []
        for path_key, pts in chart_data["paths"].items():
            if isinstance(pts, list) and pts:
                if not labels:
                    labels = [p.get("month", i) for i, p in enumerate(pts)]
                series.append({
                    "name": path_key.replace("_", " ").title(),
                    "values": [p.get("portfolio_value", p.get("value", 0)) for p in pts],
                })
        if series:
            return make_component("line_chart", {
                "title": default_title,
                "x_label": "Month",
                "y_label": "Portfolio Value (INR)",
                "labels": labels,
                "series": series,
            })
    # Generic labels/datasets shape
    if "labels" in chart_data and "datasets" in chart_data:
        return make_component("line_chart", {
            "title": chart_data.get("title") or default_title,
            "x_label": chart_data.get("x_label", "Period"),
            "y_label": chart_data.get("y_label", "INR"),
            "labels": chart_data.get("labels", []),
            "series": chart_data.get("datasets", []),
        })
    return None


def normalize_tool_components(tool_name: str, tool_result: dict[str, Any]) -> list[dict[str, Any]]:
    """Map raw service outputs from any of the 12 modules into the 11 typed UI components."""
    out: list[dict[str, Any]] = []
    if not isinstance(tool_result, dict):
        return out

    calc = tool_result.get("calculated_results") or tool_result
    chart_data = tool_result.get("chart_data") or {}

    if tool_name == "detect_investment_fear":
        label = calc.get("primary_fear_label") or calc.get("primary_fear", "Unknown")
        out.append(make_component("metric_card", {
            "title": "Identified Concern",
            "value": label,
            "subtitle": "Uncalibrated AI model estimate — guidance only",
            "metrics": [
                {"label": "Primary Fear", "value": label},
                {"label": "Secondary Concerns", "value": ", ".join(calc.get("secondary_fears", [])) or "None"},
                {"label": "Confidence (Uncalibrated)", "value": calc.get("confidence_estimate")},
            ],
        }))
        buttons = []
        for l_id in (calc.get("relevant_lesson_ids") or [])[:2]:
            buttons.append({"label": f"Open Lesson: {l_id}", "action_type": "start_lesson", "payload": {"lesson_id": l_id}})
        for s_id in (calc.get("relevant_simulation_ids") or [])[:2]:
            buttons.append({"label": f"Try Simulation: {s_id.replace('_', ' ').title()}", "action_type": "start_simulation", "payload": {"simulation_id": s_id}})
        if buttons:
            out.append(make_component("action_buttons", {"title": "Recommended Next Steps", "buttons": buttons}))

    elif tool_name in ("get_financial_lesson", "personalise_lesson", "personalise_financial_lesson", "explain_financial_concept"):
        lesson = calc.get("lesson") or calc
        title = lesson.get("title") or calc.get("concept") or "Financial Lesson"
        out.append(make_component("scenario_card", {
            "title": title,
            "scenario_id": lesson.get("lesson_id") or lesson.get("lesson_code"),
            "description": str(lesson.get("simple_explanation") or lesson.get("explanation") or tool_result.get("educational_explanation", ""))[:400],
            "highlights": [h for h in [lesson.get("real_life_analogy"), lesson.get("summary")] if h][:2],
            "metadata": {"difficulty": lesson.get("difficulty"), "is_reviewed": lesson.get("is_reviewed", False)},
        }))
        if lesson.get("related_simulation"):
            out.append(make_component("action_buttons", {
                "title": "Practice Safely",
                "buttons": [{"label": "Start Related Simulation", "action_type": "start_simulation", "payload": {"simulation_id": lesson["related_simulation"]}}],
            }))

    elif tool_name in ("generate_learning_path", "select_next_lesson", "get_learning_progress"):
        pct = float(calc.get("completion_percentage", 0.0) or 0.0)
        next_l = calc.get("next_lesson")
        if not next_l and isinstance(calc.get("learning_path"), list) and calc["learning_path"]:
            next_l = calc["learning_path"][0]
        out.append(make_component("progress_card", {
            "title": "Adaptive Learning Progress",
            "completion_percentage": pct,
            "current_level": calc.get("knowledge_level") or calc.get("recommended_difficulty"),
            "completed_lessons": calc.get("completed_lesson_ids") or [],
            "next_lesson": next_l,
            "knowledge_gaps": calc.get("knowledge_gaps") or [],
        }))

    elif tool_name in ("simulate_job_loss", "simulate_medical_emergency", "simulate_inflation", "simulate_salary_reduction", "simulate_financial_emergency"):
        cov = calc.get("initial_emergency_fund_coverage_months", calc.get("emergency_fund_coverage_months"))
        shortfall = calc.get("timelines", {}).get("emergency_unchanged_sip", {}).get("max_funding_shortfall", calc.get("maximum_funding_shortfall"))
        preserved = calc.get("cash_preserved_by_pausing_sip", 0)
        out.append(make_component("metric_card", {
            "title": "Emergency Simulation Summary",
            "value": f"{cov} months" if cov is not None else "Simulated",
            "subtitle": "Hypothetical deterministic cash-flow projection",
            "metrics": [
                {"label": "Emergency Coverage", "value": f"{cov} months"},
                {"label": "Cash Preserved (Pause SIP)", "value": f"₹{preserved:,.0f}" if isinstance(preserved, (int, float)) else str(preserved)},
                {"label": "Max Funding Shortfall", "value": f"₹{shortfall:,.0f}" if isinstance(shortfall, (int, float)) else str(shortfall)},
            ],
        }))
        ch = _extract_chart_component(chart_data, "Monthly Accessible Cash Balance (3 Timelines)")
        if ch:
            out.append(ch)
        if isinstance(shortfall, (int, float)) and shortfall > 0:
            out.append(make_component("warning_card", {
                "title": "Funding Shortfall Notice",
                "severity": "warning",
                "messages": [
                    f"Accessible cash runs short by ₹{shortfall:,.0f} under the stated assumptions.",
                    "Unmet funding needs are tracked separately and are NOT automatically treated as loans.",
                ],
            }))

    elif tool_name == "compare_emergency_scenarios":
        rows = calc.get("comparison") or calc.get("scenarios") or []
        if rows:
            out.append(make_component("comparison_table", {
                "title": "Emergency Scenario Comparison",
                "columns": ["scenario_type", "max_shortfall", "cash_preserved_by_pausing_sip", "depletion_month"],
                "rows": rows if isinstance(rows, list) else [],
            }))

    elif tool_name in ("simulate_market_crash", "simulate_market_paths", "evaluate_panic_decision"):
        rec = calc.get("recovery_requirement") or {}
        loss = calc.get("loss_metrics") or calc.get("loss_summary") or calc.get("portfolio_loss") or {}
        out.append(make_component("metric_card", {
            "title": "Market Crash Math (Hypothetical)",
            "value": f"+{rec.get('required_gain_pct_to_recover', calc.get('required_gain_pct_to_recover', 0))}% needed",
            "subtitle": "Gain required to return to prior value (not guaranteed)",
            "metrics": [
                {"label": "Crashed Value", "value": f"₹{loss.get('crashed_value', 0):,.0f}" if isinstance(loss.get("crashed_value"), (int, float)) else str(loss.get("crashed_value", "-"))},
                {"label": "Loss Amount", "value": f"₹{loss.get('loss_amount', 0):,.0f}" if isinstance(loss.get("loss_amount"), (int, float)) else str(loss.get("loss_amount", "-"))},
                {"label": "Required Recovery", "value": f"{rec.get('required_gain_pct_to_recover', calc.get('required_gain_pct_to_recover', 0))}%"},
            ],
        }))
        ch = _extract_chart_component(chart_data, "Hypothetical Market Paths")
        if ch:
            out.append(ch)
        if tool_name == "simulate_market_crash":
            out.append(make_component("action_buttons", {
                "title": "Choose a Virtual Decision",
                "buttons": [
                    {"label": "Sell Virtual Investment", "action_type": "evaluate_panic_decision", "payload": {"decision": "sell_investments"}},
                    {"label": "Continue Holding", "action_type": "evaluate_panic_decision", "payload": {"decision": "continue_holding"}},
                    {"label": "Review Liquidity First", "action_type": "evaluate_panic_decision", "payload": {"decision": "review_liquidity_requirements"}},
                ],
            }))

    elif tool_name in ("compare_parallel_lives", "simulate_return_scenarios"):
        rows = []
        for key, label in (("cash_savings", "Cash Savings"), ("fixed_deposit", "Fixed Deposit"), ("gold", "Gold"), ("mutual_funds", "Mutual Funds")):
            if key in calc and isinstance(calc[key], dict):
                entry = calc[key].get("primary_neutral", calc[key])
                rows.append({
                    "strategy": label,
                    "contributed": entry.get("total_contributions", entry.get("total_contributed")),
                    "assumed_rate_pct": entry.get("assumed_gross_return_pct"),
                    "nominal_value": entry.get("nominal_final_value"),
                    "real_value": entry.get("inflation_adjusted_final_value"),
                })
        if rows:
            out.append(make_component("comparison_table", {
                "title": "Parallel Financial Lives (Hypothetical)",
                "columns": ["strategy", "contributed", "assumed_rate_pct", "nominal_value", "real_value"],
                "rows": rows,
            }))
        ch = _extract_chart_component(chart_data, "Parallel Financial Lives Growth (Hypothetical)")
        if ch:
            out.append(ch)

    elif tool_name in ("start_life_simulation", "apply_financial_decision", "apply_life_decision"):
        state = calc.get("state") or calc
        scenario = calc.get("current_scenario") or calc.get("next_scenario") or {}
        if scenario:
            buttons = []
            for d in (scenario.get("decisions") or scenario.get("available_decisions") or scenario.get("options") or [])[:4]:
                if isinstance(d, dict):
                    buttons.append({
                        "label": d.get("label") or d.get("decision_id", "Choose"),
                        "action_type": "apply_life_decision",
                        "payload": {"session_id": state.get("session_id") or calc.get("session_id"), "decision_id": d.get("decision_id") or d.get("id")},
                    })
            out.append(make_component("scenario_card", {
                "title": f"Month {state.get('current_month', 1)}: {scenario.get('title', 'Life Scenario')}",
                "scenario_id": scenario.get("scenario_id") or scenario.get("id"),
                "description": scenario.get("description", ""),
                "highlights": [scenario.get("educational_objective", "")] if scenario.get("educational_objective") else [],
                "metadata": {"session_id": state.get("session_id") or calc.get("session_id")},
            }))
            if buttons:
                out.append(make_component("action_buttons", {"title": "Your Virtual Decisions", "buttons": buttons}))
        out.append(make_component("metric_card", {
            "title": "Virtual Financial State",
            "value": f"Month {state.get('current_month', 1)}/12",
            "subtitle": "Virtual game state — no real money moves",
            "metrics": [
                {"label": "Cash Savings", "value": f"₹{state.get('cash_savings', 0):,.0f}" if isinstance(state.get("cash_savings"), (int, float)) else str(state.get("cash_savings", 0))},
                {"label": "Emergency Fund", "value": f"₹{state.get('emergency_fund', 0):,.0f}" if isinstance(state.get("emergency_fund"), (int, float)) else str(state.get("emergency_fund", 0))},
                {"label": "Debt", "value": f"₹{state.get('debt', 0):,.0f}" if isinstance(state.get("debt"), (int, float)) else str(state.get("debt", 0))},
            ],
        }))

    elif tool_name in ("get_scam_scenario", "analyse_suspicious_message", "evaluate_scam_decision"):
        sc = calc.get("scenario") or calc
        flags = calc.get("warning_signs") or calc.get("red_flags") or sc.get("warning_signs") or []
        out.append(make_component("scenario_card", {
            "title": sc.get("title") or "Scam Awareness Check",
            "scenario_id": sc.get("scenario_id") or sc.get("id"),
            "description": str(sc.get("fictional_message") or sc.get("message") or tool_result.get("educational_explanation", ""))[:400],
            "highlights": [str(f) for f in flags[:4]],
            "metadata": {"risk_level": calc.get("educational_risk_level") or calc.get("risk_level")},
        }))
        if flags:
            out.append(make_component("warning_card", {
                "title": "Warning Signs Identified",
                "severity": "high",
                "messages": [str(f) for f in flags[:5]],
            }))

    elif tool_name in ("calculate_goal_cost", "calculate_required_contribution", "compare_goal_scenarios", "simulate_goal_plan"):
        if "future_inflation_adjusted_cost" in calc:
            out.append(make_component("metric_card", {
                "title": "Inflation-Adjusted Goal Cost",
                "value": f"₹{calc['future_inflation_adjusted_cost']:,.0f}",
                "subtitle": f"Today: ₹{calc.get('present_goal_cost', 0):,.0f} | Inflation impact: ₹{calc.get('inflation_impact', 0):,.0f}",
            }))
        elif "required_monthly_contribution" in calc:
            out.append(make_component("metric_card", {
                "title": "Required Monthly Contribution",
                "value": f"₹{calc['required_monthly_contribution']:,.0f}/month",
                "subtitle": "Hypothetical projection — not guaranteed",
            }))
        elif "scenarios" in calc and isinstance(calc["scenarios"], list):
            out.append(make_component("comparison_table", {
                "title": "Goal Return Scenarios (Hypothetical)",
                "columns": list(calc["scenarios"][0].keys())[:4] if calc["scenarios"] else ["scenario"],
                "rows": calc["scenarios"][:6],
            }))

    elif tool_name in ("analyse_transactions", "generate_financial_insights"):
        metrics = calc.get("metrics") or calc
        out.append(make_component("metric_card", {
            "title": "Consented Cash-Flow Summary",
            "value": f"Savings ratio: {metrics.get('savings_ratio_pct', metrics.get('savings_ratio', 0))}%",
            "subtitle": "Statistical summary excluding transfers/refunds/duplicates",
            "metrics": [
                {"label": "Total Income", "value": metrics.get("total_income", metrics.get("monthly_income_avg"))},
                {"label": "Total Expenses", "value": metrics.get("total_expenses", metrics.get("monthly_expense_avg"))},
                {"label": "Monthly Surplus", "value": metrics.get("monthly_surplus", metrics.get("net_cashflow"))},
            ],
        }))
        cats = calc.get("categories") or calc.get("spending_categories") or {}
        if isinstance(cats, list):
            cats = {r["category"]: r["total_amount"] for r in cats if "total_amount" in r}
        if isinstance(cats, dict) and cats:
            out.append(make_component("bar_chart", {
                "title": "Spending by Category",
                "labels": list(cats.keys())[:8],
                "series": [{"name": "Spend (INR)", "values": [v.get("total", v) if isinstance(v, dict) else v for v in list(cats.values())[:8]]}],
            }))

    elif tool_name in ("generate_assessment", "start_financial_assessment", "evaluate_answer", "submit_assessment_answer"):
        q = calc.get("current_question") or calc.get("next_question")
        if not isinstance(q, dict) and isinstance(calc.get("questions"), list) and calc["questions"]:
            q = calc["questions"][0]
        if isinstance(q, dict):
            out.append(make_component("quiz_card", {
                "session_id": calc.get("session_id"),
                "question_id": q.get("question_id") or q.get("id", ""),
                "question": q.get("question") or q.get("prompt", ""),
                "options": q.get("options") or [],
                "topic": q.get("topic"),
                "difficulty": q.get("difficulty"),
                "progress": f"{calc.get('answered_count', 0) + 1}/{calc.get('total_questions', '?')}",
            }))
        elif "is_correct" in calc:
            out.append(make_component("metric_card", {
                "title": "Answer Evaluation",
                "value": "Correct" if calc["is_correct"] else "Needs Revision",
                "subtitle": (f"Final quiz score: {calc['literacy_score']}%. " if calc.get("literacy_score") is not None else "") + calc.get("explanation", "Quiz scores do not equal financial readiness."),
            }))

    elif tool_name == "get_financial_readiness" and tool_result.get("readiness"):
        score = tool_result["readiness"]
        out.append(make_component("metric_card", {
            "title": "Financial readiness", "value": f"{score['readiness_score']}/100",
            "subtitle": f"Emergency coverage {score['emergency_coverage_months']} months",
            "metrics": [{"label": "Monthly surplus (INR)", "value": score["monthly_surplus"]}],
        }))
    elif tool_name == "get_financial_profile":
        fp = tool_result.get("financial_profile") or {}
        if fp:
            out.append(make_component("metric_card", {
                "title": "Saved Financial Profile",
                "value": f"₹{float(fp.get('monthly_income', 0)):,.0f}/month",
                "subtitle": "Authorised profile used for deterministic simulations",
                "metrics": [
                    {"label": "Emergency Fund", "value": f"₹{float(fp.get('emergency_fund', 0)):,.0f}"},
                    {"label": "Monthly EMI", "value": f"₹{float(fp.get('monthly_emi', 0)):,.0f}"},
                    {"label": "Monthly SIP", "value": f"₹{float(fp.get('monthly_sip', 0)):,.0f}"},
                ],
            }))

    elif tool_name == "get_financial_faq":
        faqs = calc.get("faqs") or []
        if faqs:
            top = faqs[0]
            out.append(make_component("scenario_card", {
                "title": top.get("question", "Financial FAQ"),
                "scenario_id": top.get("id"),
                "description": top.get("answer", ""),
                "highlights": [f"Topic: {top.get('topic', 'general')}"],
                "metadata": {"source": "reviewed_faq"},
            }))

    return validate_components_safe(out)
