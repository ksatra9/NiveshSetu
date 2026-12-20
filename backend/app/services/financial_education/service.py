"""Feature 2 — Independent Personalised Financial Education service.

Teaches first-time investors across 17 starter topics using:
- Deterministic Python (Decimal) numerical examples and chart data (never LLM math)
- Relatable occupation-specific analogies (e.g., small merchant product mix for diversification)
- Consent-aware personalisation backed by existing Supabase repositories
- Gemini explanation/personalisation anchored to reviewed/starter content
- 7 XSS-safe structured chatbot UI components
- Hard guard ensuring generated lessons are never automatically marked as reviewed

No RAG, embeddings, or vector databases.
"""

from decimal import Decimal
from typing import Any
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.data_loader import load_json_dataset
from app.core.exceptions import ResourceNotFoundError
from app.core.financial_calculations import (
    adjust_for_inflation,
    apply_fee_and_hypothetical_tax,
    deflate_to_present,
    future_value_lumpsum,
    future_value_sip,
    recovery_gain_required_pct,
    round_inr,
    to_float_inr,
)
from app.core.safety_rules import (
    STANDARD_DISCLAIMERS,
    check_no_sensitive_credentials,
    sanitize_educational_text,
)
from app.database.repositories import (
    ConversationRepository,
    EducationRepository,
    FearRepository,
    FinancialProfileRepository,
    GoalRepository,
    LearningRepository,
    MessageRepository,
    ProfileRepository,
)
from app.database.repositories.fear_repository import db_to_canonical_fear
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.education import ExplainConceptRequest, PersonaliseLessonRequest

EDUCATION_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's calm, patient financial education teacher for first-time "
    "Indian investors, salaried workers, small merchants, freelancers, gig workers, and "
    "traditional FD/gold savers.\n"
    "Strict rules:\n"
    "1) NEVER invent, change, or recalculate financial numbers; ONLY explain the exact "
    "Python-calculated hypothetical numbers provided to you.\n"
    "2) NEVER recommend specific stocks, mutual fund schemes, crypto, or securities to buy or sell.\n"
    "3) NEVER promise or imply guaranteed returns for market-linked investments or gold.\n"
    "4) Respect traditional savings (FD/gold) as understandable priorities, never mock or judge.\n"
    "5) Use simple, jargon-free language matched to the user's knowledge level, occupation, "
    "and requested preferred_language."
)

SIMULATION_REGISTRY: dict[str, dict[str, str]] = {
    "emergency_simulator": {
        "name": "Financial Emergency Simulator",
        "endpoint": "/api/emergency/simulate",
        "description": "Compare normal life, unchanged SIP, and safety-based SIP pause during crises.",
        "button_label": "Start Emergency Simulator",
    },
    "panic_simulator": {
        "name": "Investment Panic Simulator",
        "endpoint": "/api/panic/simulate",
        "description": "Experience 10%–50% market drops and asymmetric recovery math without real risk.",
        "button_label": "Start Panic Simulator",
    },
    "parallel_lives": {
        "name": "Parallel Financial Lives Simulator",
        "endpoint": "/api/parallel/compare",
        "description": "Compare Cash, FD, Gold, and Mutual Funds across inflation and market scenarios.",
        "button_label": "Start Parallel Lives Simulator",
    },
    "life_decision": {
        "name": "Life Decision Simulator",
        "endpoint": "/api/life/start",
        "description": "Play 12 virtual months of realistic financial decisions and reviews.",
        "button_label": "Start Life Simulator",
    },
    "scam_awareness": {
        "name": "Investment Scam Awareness",
        "endpoint": "/api/scam/scenarios",
        "description": "Spot red flags in fictional fraud offers and learn safe responses.",
        "button_label": "Start Scam Awareness",
    },
    "goal_planning": {
        "name": "Financial Goal Planning",
        "endpoint": "/api/goals/simulate",
        "description": "Calculate inflation-adjusted goal costs and monthly contribution requirements.",
        "button_label": "Start Goal Planner",
    },
    "financial_insights": {
        "name": "Personalised Financial Insights",
        "endpoint": "/api/insights/analyse",
        "description": "Analyse cashflow, savings ratio, spending anomalies, and round-up potential.",
        "button_label": "Open Financial Insights",
    },
}

_ILLUSTRATIVE_BENCHMARK_INCOME = Decimal("30000")
_ILLUSTRATIVE_BENCHMARK_EXPENSES = Decimal("21000")
_ILLUSTRATIVE_BENCHMARK_SAVINGS = Decimal("45000")


def _lessons_list() -> list[dict[str, Any]]:
    return load_json_dataset("financial_lessons.json")


def _lessons_by_id() -> dict[str, dict[str, Any]]:
    return {item["lesson_id"]: item for item in _lessons_list()}


def _normalize_occupation(occupation: str | None) -> str:
    low = (occupation or "").strip().lower()
    if not low:
        return "default"
    if any(k in low for k in ("merchant", "shop", "kirana", "store", "retail", "trader", "business")):
        return "small_merchant"
    if any(k in low for k in ("gig", "delivery", "driver", "rider", "cab")):
        return "gig_worker"
    if any(k in low for k in ("freelanc", "consult", "creator", "contract", "self")):
        return "freelancer"
    if any(k in low for k in ("salar", "employee", "office", "engineer", "teacher", "bank")):
        return "salaried"
    return "default"


def _select_analogy(lesson: dict[str, Any], occupation: str | None) -> str:
    occ_key = _normalize_occupation(occupation)
    analogies = lesson.get("occupation_analogies") or {}
    return analogies.get(occ_key) or analogies.get("default") or lesson.get("real_life_example", "")


def _pick_next_lesson_id(lesson: dict[str, Any], completed_lessons: list[str] | None = None) -> str:
    completed = set(completed_lessons or [])
    candidate = lesson.get("suggested_next_topic")
    if candidate and candidate not in completed and candidate != lesson["lesson_id"]:
        return candidate
    for item in _lessons_list():
        lid = item["lesson_id"]
        if lid != lesson["lesson_id"] and lid not in completed:
            return lid
    return candidate or "LES_INCOME_EXPENSES"


def get_financial_topics(
    difficulty: str | None = None,
    category: str | None = None,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    """List all 17 financial education topics with optional difficulty/category filters."""
    lessons = _lessons_list()
    if difficulty:
        lessons = [l for l in lessons if l["difficulty"].lower() == difficulty.lower()]
    if category:
        lessons = [
            l for l in lessons
            if str(l.get("category") or l.get("topic", "")).lower() == category.lower()
        ]

    completed_ids: set[str] = set()
    if authenticated_user_id:
        progress_rows = LearningRepository().list_progress(authenticated_user_id)
        for row in progress_rows:
            if row.get("status") == "completed":
                completed_ids.add(str(row.get("lesson_id")))

    summaries = [
        {
            "lesson_id": l["lesson_id"],
            "lesson_code": l.get("lesson_code", l["lesson_id"]),
            "topic": l.get("topic"),
            "category": l.get("category", l.get("topic", "general")),
            "title": l["title"],
            "difficulty": l["difficulty"],
            "learning_objective": l["learning_objective"],
            "related_simulation": l["related_simulation"],
            "estimated_minutes": l.get("estimated_minutes", 6),
            "is_reviewed": bool(l.get("is_reviewed", False)),
            "content_version": int(l.get("content_version", 1)),
            "suggested_next_topic": l.get("suggested_next_topic"),
            "is_completed": l["lesson_id"] in completed_ids,
        }
        for l in lessons
    ]
    return build_response(
        feature="financial_education",
        input_assumptions={"difficulty_filter": difficulty, "category_filter": category},
        calculated_results={"total_topics": len(summaries), "topics": summaries},
        educational_explanation=(
            f"Showing {len(summaries)} financial education topics designed for first-time investors, "
            "traditional savers, salaried employees, small merchants, freelancers, and gig workers."
        ),
        available_actions=[
            {
                "action_id": "view_lesson",
                "label": "Open a lesson",
                "description": "Fetch full lesson content and optional personalised explanation.",
                "target_endpoint": "/api/education/lessons/{lesson_id}",
            },
            {
                "action_id": "personalise_lesson",
                "label": "Personalise a lesson",
                "description": "Tailor analogies and deterministic Python examples to your profile with consent.",
                "target_endpoint": "/api/education/personalise",
            },
        ],
    )


# Backward-compatible alias
list_education_topics = get_financial_topics


def get_related_simulation(lesson_id: str) -> dict[str, Any]:
    """Return metadata for the simulation paired with a lesson."""
    lesson = _lessons_by_id().get(lesson_id)
    if lesson is None:
        raise ResourceNotFoundError(
            f"Financial lesson '{lesson_id}' was not found.",
            details={"lesson_id": lesson_id},
        )
    sim_id = lesson["related_simulation"]
    sim_info = SIMULATION_REGISTRY.get(
        sim_id,
        {
            "name": sim_id,
            "endpoint": "/api/education/topics",
            "description": "Interactive practice module related to this lesson.",
            "button_label": f"Start {sim_id}",
        },
    )
    return {"simulation_id": sim_id, **sim_info}


def generate_knowledge_check(
    lesson_id: str,
    *,
    user_answer: str | None = None,
) -> dict[str, Any]:
    """Build a structured knowledge check from the lesson and optionally grade deterministically."""
    lesson = _lessons_by_id().get(lesson_id)
    if lesson is None:
        raise ResourceNotFoundError(
            f"Financial lesson '{lesson_id}' was not found.",
            details={"lesson_id": lesson_id},
        )
    ka = lesson["knowledge_assessment"]
    result: dict[str, Any] = {
        "lesson_id": lesson_id,
        "title": f"Knowledge Check: {lesson['title']}",
        "check_type": "mcq",
        "question": ka["question"],
        "options": list(ka["options"]),
        "completion_criteria": lesson["completion_criteria"],
    }
    if user_answer is not None:
        is_correct = str(user_answer).strip().lower() == str(ka["correct_option"]).strip().lower()
        result["evaluation"] = {
            "user_answer": user_answer,
            "is_correct": is_correct,
            "correct_option": ka["correct_option"],
            "explanation": ka.get(
                "explanation",
                f"The best choice is '{ka['correct_option']}'.",
            ),
        }
    return result


def generate_personalised_example(
    lesson_id: str,
    *,
    occupation: str | None = None,
    monthly_income: float | Decimal | None = None,
    monthly_expenses: float | Decimal | None = None,
    savings: float | Decimal | None = None,
    consent_given: bool = False,
    preferred_language: str = "en",
) -> dict[str, Any]:
    """Compute a deterministic Python (Decimal) hypothetical example and chart for any of the 17 topics.

    Personal financial figures are used ONLY when `consent_given=True`.
    """
    lesson = _lessons_by_id().get(lesson_id)
    if lesson is None:
        raise ResourceNotFoundError(
            f"Financial lesson '{lesson_id}' was not found.",
            details={"lesson_id": lesson_id},
        )

    has_supplied_income = monthly_income is not None and float(monthly_income) > 0
    used_personal_income = bool(consent_given and has_supplied_income)

    if used_personal_income:
        income = round_inr(monthly_income)  # type: ignore[arg-type]
        expenses = (
            round_inr(monthly_expenses)
            if monthly_expenses is not None and float(monthly_expenses) >= 0
            else round_inr(income * Decimal("0.70"))
        )
        cur_savings = (
            round_inr(savings)
            if savings is not None and float(savings) >= 0
            else round_inr(income * Decimal("1.5"))
        )
        source_label = "your consented monthly income (hypothetical illustration)"
    else:
        income = _ILLUSTRATIVE_BENCHMARK_INCOME
        expenses = _ILLUSTRATIVE_BENCHMARK_EXPENSES
        cur_savings = _ILLUSTRATIVE_BENCHMARK_SAVINGS
        source_label = "a generic illustrative benchmark of INR 30,000/month (consent not applied)"

    surplus = max(Decimal("0.00"), round_inr(income - expenses))
    essential = round_inr(income * Decimal("0.55"))
    wants = round_inr(income * Decimal("0.25"))
    save_target = round_inr(income * Decimal("0.20"))
    sip_amt = max(Decimal("500.00"), round_inr(income * Decimal("0.10")))
    ef_target_6m = round_inr(essential * Decimal("6"))
    analogy = _select_analogy(lesson, occupation)
    topic = str(lesson.get("topic") or lesson.get("category") or "general")

    metrics: dict[str, Any] = {}
    assumptions: dict[str, Any] = {
        "monthly_income_used_inr": to_float_inr(income),
        "monthly_expenses_used_inr": to_float_inr(expenses),
        "savings_used_inr": to_float_inr(cur_savings),
        "used_personal_income": used_personal_income,
        "consent_applied": used_personal_income,
        "occupation_group": _normalize_occupation(occupation),
        "preferred_language": preferred_language,
    }
    chart_data: dict[str, Any]
    summary_text: str

    if topic in ("income_expenses",):
        metrics = {
            "monthly_income_inr": to_float_inr(income),
            "monthly_expenses_inr": to_float_inr(expenses),
            "monthly_surplus_inr": to_float_inr(surplus),
            "savings_rate_pct": round(float(surplus / income * Decimal("100")), 2) if income > 0 else 0.0,
        }
        chart_data = {
            "chart_type": "bar",
            "title": "Monthly Cashflow Breakdown (Hypothetical INR)",
            "labels": ["Income", "Expenses", "Surplus"],
            "series": {"amount_inr": [metrics["monthly_income_inr"], metrics["monthly_expenses_inr"], metrics["monthly_surplus_inr"]]},
        }
        summary_text = (
            f"Using {source_label}, INR {income:,.0f} income minus INR {expenses:,.0f} expenses "
            f"leaves a hypothetical monthly surplus of INR {surplus:,.0f}."
        )

    elif topic in ("budgeting",):
        metrics = {
            "needs_50_pct_inr": to_float_inr(round_inr(income * Decimal("0.50"))),
            "wants_30_pct_inr": to_float_inr(round_inr(income * Decimal("0.30"))),
            "savings_20_pct_inr": to_float_inr(save_target),
        }
        chart_data = {
            "chart_type": "bar",
            "title": "50/30/20 Illustrative Budget Plan (INR)",
            "labels": ["Essentials (50%)", "Lifestyle (30%)", "Savings (20%)"],
            "series": {"amount_inr": [metrics["needs_50_pct_inr"], metrics["wants_30_pct_inr"], metrics["savings_20_pct_inr"]]},
        }
        summary_text = (
            f"On {source_label} (INR {income:,.0f}/month), a 50/30/20 split allocates "
            f"INR {metrics['needs_50_pct_inr']:,.0f} to essentials, INR {metrics['wants_30_pct_inr']:,.0f} to wants, "
            f"and INR {metrics['savings_20_pct_inr']:,.0f} to savings."
        )

    elif topic in ("savings",):
        daily_save = max(Decimal("50.00"), round_inr(save_target / Decimal("30")))
        m6 = future_value_sip(save_target, 3.5, 6)
        m12 = future_value_sip(save_target, 3.5, 12)
        m24 = future_value_sip(save_target, 3.5, 24)
        metrics = {
            "monthly_saving_inr": to_float_inr(save_target),
            "approx_daily_inr": to_float_inr(daily_save),
            "balance_6m_inr": to_float_inr(m6),
            "balance_12m_inr": to_float_inr(m12),
            "balance_24m_inr": to_float_inr(m24),
        }
        chart_data = {
            "chart_type": "line",
            "title": "Consistent Monthly Savings Growth (3.5% p.a. Illustrative)",
            "labels": ["6 Months", "12 Months", "24 Months"],
            "series": {"balance_inr": [metrics["balance_6m_inr"], metrics["balance_12m_inr"], metrics["balance_24m_inr"]]},
        }
        summary_text = (
            f"Setting aside INR {save_target:,.0f}/month (about INR {daily_save:,.0f}/day) on {source_label} "
            f"grows to approximately INR {m12:,.0f} in 12 months at a hypothetical 3.5% annual savings rate."
        )

    elif topic in ("inflation",):
        cost_5y = adjust_for_inflation(expenses, 6, 5)
        cost_10y = adjust_for_inflation(expenses, 6, 10)
        real_10y = deflate_to_present(cur_savings, 6, 10)
        assumptions["annual_inflation_pct"] = 6.0
        metrics = {
            "today_monthly_expenses_inr": to_float_inr(expenses),
            "expenses_in_5y_inr": to_float_inr(cost_5y),
            "expenses_in_10y_inr": to_float_inr(cost_10y),
            "savings_real_value_in_10y_inr": to_float_inr(real_10y),
        }
        chart_data = {
            "chart_type": "bar",
            "title": "Impact of 6% Annual Inflation on Monthly Expenses (INR)",
            "labels": ["Today", "In 5 Years", "In 10 Years"],
            "series": {"monthly_cost_inr": [metrics["today_monthly_expenses_inr"], metrics["expenses_in_5y_inr"], metrics["expenses_in_10y_inr"]]},
        }
        summary_text = (
            f"At 6% illustrative annual inflation, monthly expenses of INR {expenses:,.0f} today "
            f"could cost INR {cost_5y:,.0f} in 5 years and INR {cost_10y:,.0f} in 10 years."
        )

    elif topic in ("compounding", "sip"):
        years_list = [1, 3, 5, 10]
        contributed = [to_float_inr(sip_amt * Decimal(y * 12)) for y in years_list]
        fv_10 = [to_float_inr(future_value_sip(sip_amt, 10, y * 12)) for y in years_list]
        assumptions["assumed_annual_return_pct_non_guaranteed"] = 10.0
        metrics = {
            "monthly_sip_inr": to_float_inr(sip_amt),
            "contributed_10y_inr": contributed[-1],
            "hypothetical_value_5y_inr": fv_10[2],
            "hypothetical_value_10y_inr": fv_10[-1],
            "hypothetical_gain_10y_inr": to_float_inr(Decimal(str(fv_10[-1])) - Decimal(str(contributed[-1]))),
        }
        chart_data = {
            "chart_type": "line",
            "title": f"Hypothetical INR {sip_amt:,.0f}/month Contribution (10% p.a. Non-Guaranteed)",
            "labels": ["1 Yr", "3 Yrs", "5 Yrs", "10 Yrs"],
            "series": {"total_contributed_inr": contributed, "hypothetical_value_inr": fv_10},
        }
        summary_text = (
            f"A hypothetical INR {sip_amt:,.0f}/month contribution (10% of {source_label}) totals "
            f"INR {contributed[-1]:,.0f} contributed over 10 years and illustrates INR {fv_10[-1]:,.0f} "
            "at an assumed 10% annual return (strictly non-guaranteed)."
        )

    elif topic in ("emergency_fund", "liquidity"):
        months_covered = round(float(cur_savings / essential), 2) if essential > 0 else 0.0
        gap = max(Decimal("0.00"), round_inr(ef_target_6m - cur_savings))
        metrics = {
            "monthly_essentials_inr": to_float_inr(essential),
            "current_savings_inr": to_float_inr(cur_savings),
            "emergency_target_6m_inr": to_float_inr(ef_target_6m),
            "months_covered": months_covered,
            "shortfall_inr": to_float_inr(gap),
        }
        chart_data = {
            "chart_type": "bar",
            "title": "Emergency Reserve Coverage Check (INR)",
            "labels": ["Current Savings", "3-Month Target", "6-Month Target"],
            "series": {"amount_inr": [metrics["current_savings_inr"], to_float_inr(essential * Decimal("3")), metrics["emergency_target_6m_inr"]]},
        }
        summary_text = (
            f"On {source_label}, 6 months of essentials (INR {essential:,.0f}/mo) is INR {ef_target_6m:,.0f}. "
            f"Current savings of INR {cur_savings:,.0f} cover roughly {months_covered:.1f} months."
        )

    elif topic in ("fd",):
        principal = max(Decimal("10000.00"), cur_savings)
        gross_fv = future_value_lumpsum(principal, 6.5, 60)
        tax, net_fv, _ = apply_fee_and_hypothetical_tax(principal, gross_fv, 10.0)
        real_fv = deflate_to_present(net_fv, 6.0, 5)
        assumptions["fd_rate_pct"] = 6.5
        assumptions["hypothetical_tax_rate_pct"] = 10.0
        assumptions["annual_inflation_pct"] = 6.0
        metrics = {
            "principal_inr": to_float_inr(principal),
            "gross_5y_value_inr": to_float_inr(gross_fv),
            "hypothetical_tax_inr": to_float_inr(tax),
            "net_5y_value_inr": to_float_inr(net_fv),
            "inflation_adjusted_5y_inr": to_float_inr(real_fv),
        }
        chart_data = {
            "chart_type": "bar",
            "title": "5-Year Hypothetical FD Value: Nominal vs Real (INR)",
            "labels": ["Principal", "Net After 10% Tax", "Real Value (6% Inflation)"],
            "series": {"amount_inr": [metrics["principal_inr"], metrics["net_5y_value_inr"], metrics["inflation_adjusted_5y_inr"]]},
        }
        summary_text = (
            f"INR {principal:,.0f} at a hypothetical 6.5% p.a. FD rate grows to INR {net_fv:,.0f} after 10% tax "
            f"over 5 years, which equals about INR {real_fv:,.0f} in today's purchasing power at 6% inflation."
        )

    elif topic in ("gold",):
        principal = max(Decimal("10000.00"), cur_savings)
        down_val = future_value_lumpsum(principal, -4.0, 60)
        neutral_val = future_value_lumpsum(principal, 7.0, 60)
        up_val = future_value_lumpsum(principal, 11.0, 60)
        metrics = {
            "principal_inr": to_float_inr(principal),
            "downside_5y_inr": to_float_inr(down_val),
            "neutral_5y_inr": to_float_inr(neutral_val),
            "upside_5y_inr": to_float_inr(up_val),
        }
        chart_data = {
            "chart_type": "bar",
            "title": "5-Year Hypothetical Gold Scenarios (Non-Guaranteed, INR)",
            "labels": ["Weak (-4%/yr)", "Neutral (7%/yr)", "Strong (11%/yr)"],
            "series": {"value_inr": [metrics["downside_5y_inr"], metrics["neutral_5y_inr"], metrics["upside_5y_inr"]]},
        }
        summary_text = (
            f"Over 5 years, INR {principal:,.0f} in gold can fluctuate widely: from INR {down_val:,.0f} "
            f"in a weak stretch to INR {neutral_val:,.0f} (neutral) or INR {up_val:,.0f} (strong) — never guaranteed."
        )

    elif topic in ("risk_and_return", "investment_psychology"):
        base = max(Decimal("10000.00"), cur_savings)
        drops = [10, 20, 30, 50]
        rec_pcts = [float(recovery_gain_required_pct(d)) for d in drops]
        val_after_20 = round_inr(base * Decimal("0.80"))
        metrics = {
            "starting_amount_inr": to_float_inr(base),
            "value_after_20pct_drop_inr": to_float_inr(val_after_20),
            "recovery_needed_from_20pct_drop_pct": float(recovery_gain_required_pct(20)),
            "recovery_needed_from_50pct_drop_pct": float(recovery_gain_required_pct(50)),
        }
        chart_data = {
            "chart_type": "bar",
            "title": "Asymmetric Gain Needed to Recover From a Drop (%)",
            "labels": ["-10% Drop", "-20% Drop", "-30% Drop", "-50% Drop"],
            "series": {"required_gain_pct": rec_pcts},
        }
        summary_text = (
            f"If INR {base:,.0f} falls 20% to INR {val_after_20:,.0f}, it needs a +25% gain to break even; "
            "a 50% drop requires a +100% gain just to get back to the start."
        )

    elif topic in ("diversification", "mutual_funds", "stock_market_basics"):
        alloc_total = max(Decimal("10000.00"), cur_savings)
        cash_part = round_inr(alloc_total * Decimal("0.30"))
        fd_part = round_inr(alloc_total * Decimal("0.30"))
        gold_part = round_inr(alloc_total * Decimal("0.10"))
        mf_part = round_inr(alloc_total - cash_part - fd_part - gold_part)
        metrics = {
            "illustrative_total_inr": to_float_inr(alloc_total),
            "emergency_cash_bucket_inr": to_float_inr(cash_part),
            "fixed_income_bucket_inr": to_float_inr(fd_part),
            "gold_bucket_inr": to_float_inr(gold_part),
            "diversified_equity_bucket_inr": to_float_inr(mf_part),
            "monthly_surplus_context_inr": to_float_inr(save_target),
        }
        chart_data = {
            "chart_type": "bar",
            "title": "Illustrative Diversified Concept Split (Educational Only, INR)",
            "labels": ["Liquid Cash (30%)", "Fixed Income (30%)", "Gold (10%)", "Diversified Equity (30%)"],
            "series": {"amount_inr": [metrics["emergency_cash_bucket_inr"], metrics["fixed_income_bucket_inr"], metrics["gold_bucket_inr"], metrics["diversified_equity_bucket_inr"]]},
        }
        summary_text = (
            f"Using {source_label}, splitting an illustrative INR {alloc_total:,.0f} across four roles—"
            f"cash (INR {cash_part:,.0f}), fixed income (INR {fd_part:,.0f}), gold (INR {gold_part:,.0f}), "
            f"and diversified equity concepts (INR {mf_part:,.0f})—shows how diversification reduces single-asset dependence "
            "(educational illustration only, not a personalised recommendation)."
        )

    elif topic in ("financial_goals",):
        goal_today = round_inr(income * Decimal("10"))
        goal_5y = adjust_for_inflation(goal_today, 6, 5)
        goal_10y = adjust_for_inflation(goal_today, 6, 10)
        assumptions["annual_inflation_pct"] = 6.0
        metrics = {
            "goal_cost_today_inr": to_float_inr(goal_today),
            "goal_cost_5y_inr": to_float_inr(goal_5y),
            "goal_cost_10y_inr": to_float_inr(goal_10y),
        }
        chart_data = {
            "chart_type": "bar",
            "title": "Hypothetical Goal Cost Adjusted for 6% Inflation (INR)",
            "labels": ["Today", "In 5 Years", "In 10 Years"],
            "series": {"goal_cost_inr": [metrics["goal_cost_today_inr"], metrics["goal_cost_5y_inr"], metrics["goal_cost_10y_inr"]]},
        }
        summary_text = (
            f"A goal costing INR {goal_today:,.0f} today (10x monthly income benchmark) could cost "
            f"INR {goal_5y:,.0f} in 5 years and INR {goal_10y:,.0f} in 10 years at 6% illustrative inflation."
        )

    else:  # fraud_prevention and safe fallback
        scam_loss_example = round_inr(min(cur_savings, income))
        metrics = {
            "example_amount_at_risk_inr": to_float_inr(scam_loss_example),
            "months_of_savings_lost_pct": round(float(scam_loss_example / max(cur_savings, Decimal("1")) * Decimal("100")), 1),
            "official_cyber_helpline": "1930",
        }
        chart_data = {
            "chart_type": "bar",
            "title": "Protecting Savings From Fraud: Safe vs Unverified Risk (INR)",
            "labels": ["Savings Kept Safe", "At Risk if OTP Shared"],
            "series": {"amount_inr": [to_float_inr(cur_savings), metrics["example_amount_at_risk_inr"]]},
        }
        summary_text = (
            f"Sharing an OTP or paying an unverified 'guaranteed return' app can put INR {scam_loss_example:,.0f} "
            f"({source_label}) at immediate risk. Official Indian cyber fraud helpline: 1930."
        )

    return {
        "lesson_id": lesson_id,
        "calculation_engine": "deterministic_python_decimal",
        "used_personal_income": used_personal_income,
        "consent_applied": used_personal_income,
        "analogy": analogy,
        "assumptions": assumptions,
        "metrics": metrics,
        "summary_text": summary_text,
        "chart_data": chart_data,
        "disclaimer": STANDARD_DISCLAIMERS["no_guarantee"],
    }


def get_financial_lesson(
    lesson_id: str,
    *,
    occupation: str | None = None,
    monthly_income: float | None = None,
    monthly_expenses: float | None = None,
    savings: float | None = None,
    consent_given: bool = False,
    preferred_language: str = "en",
) -> dict[str, Any]:
    """Return a single lesson with all legacy keys AND all 11 required structural elements."""
    raw = _lessons_by_id().get(lesson_id)
    if raw is None:
        raise ResourceNotFoundError(
            f"Financial lesson '{lesson_id}' was not found.",
            details={"lesson_id": lesson_id},
        )
    lesson = dict(raw)
    related_sim_details = get_related_simulation(lesson_id)
    num_example = generate_personalised_example(
        lesson_id,
        occupation=occupation,
        monthly_income=monthly_income,
        monthly_expenses=monthly_expenses,
        savings=savings,
        consent_given=consent_given,
        preferred_language=preferred_language,
    )
    knowledge_check = generate_knowledge_check(lesson_id)

    # Keep legacy keys intact while exposing all 11 required lesson structure fields.
    lesson.update({
        "lesson_code": raw.get("lesson_code", lesson_id),
        "category": raw.get("category", raw.get("topic", "general")),
        "estimated_minutes": raw.get("estimated_minutes", 6),
        "is_reviewed": bool(raw.get("is_reviewed", False)),
        "content_version": int(raw.get("content_version", 1)),
        "lesson_title": raw["title"],
        "simple_explanation": raw["reviewed_explanation"],
        "real_life_analogy": _select_analogy(raw, occupation),
        "personalised_numerical_example": num_example,
        "financial_risks": list(raw.get("financial_risks", [])),
        "related_simulation_details": related_sim_details,
        "knowledge_check": knowledge_check,
        "lesson_summary": raw.get("lesson_summary", raw["learning_objective"]),
        "suggested_next_topic": raw.get("suggested_next_topic", "LES_INCOME_EXPENSES"),
    })
    return lesson


def _build_chatbot_components(
    *,
    lesson: dict[str, Any],
    explanation: str,
    analogy: str,
    numerical_example: dict[str, Any],
    knowledge_check: dict[str, Any],
    related_sim: dict[str, Any],
    suggested_next_topic: str,
) -> list[dict[str, Any]]:
    """Build all 7 required XSS-safe structured chatbot UI components."""
    components = [
        {
            "type": "lesson_card",
            "lesson_id": lesson["lesson_id"],
            "title": lesson["title"],
            "difficulty": lesson["difficulty"],
            "estimated_minutes": lesson.get("estimated_minutes", 6),
            "learning_objective": lesson["learning_objective"],
            "explanation": explanation,
            "financial_risks": lesson.get("financial_risks", []),
            "summary": lesson.get("lesson_summary", ""),
            "suggested_next_topic": suggested_next_topic,
            "is_reviewed": bool(lesson.get("is_reviewed", False)),
        },
        {
            "type": "real_life_example_card",
            "title": "Real-Life Example & Analogy",
            "analogy": analogy,
            "example": lesson["real_life_example"],
        },
        {
            "type": "financial_calculation_card",
            "title": "Hypothetical Numerical Example (Python Calculated)",
            "summary": numerical_example["summary_text"],
            "metrics": numerical_example["metrics"],
            "used_personal_income": numerical_example["used_personal_income"],
            "calculation_engine": numerical_example["calculation_engine"],
            "disclaimer": numerical_example["disclaimer"],
        },
        {
            "type": "interactive_chart",
            "title": numerical_example["chart_data"]["title"],
            "chart_type": numerical_example["chart_data"]["chart_type"],
            "chart_data": numerical_example["chart_data"],
        },
        {
            "type": "knowledge_check",
            **knowledge_check,
        },
        {
            "type": "start_simulation_button",
            "label": related_sim.get("button_label", f"Try {related_sim['name']}"),
            "simulation_id": related_sim["simulation_id"],
            "target_endpoint": related_sim["endpoint"],
            "description": related_sim["description"],
        },
        {
            "type": "complete_lesson_button",
            "label": f"Complete {lesson['title']}",
            "lesson_id": lesson["lesson_id"],
            "target_endpoint": "/api/learning/complete",
            "suggested_next_topic": suggested_next_topic,
        },
    ]
    return validate_safe_components(components)


def _load_user_education_context(
    user_id: str,
    conversation_id: str | None,
    *,
    request_consent: bool,
) -> dict[str, Any]:
    """Load authorised education context from existing Supabase tables."""
    ctx: dict[str, Any] = {
        "occupation": None,
        "preferred_language": None,
        "investment_experience": None,
        "financial_data_consent": False,
        "monthly_income": None,
        "monthly_expenses": None,
        "savings": None,
        "investment_fears": [],
        "financial_goals": [],
        "completed_lessons": [],
        "recent_messages": [],
        "sources_loaded": [],
    }
    profile = ProfileRepository().get_by_id(user_id)
    if profile:
        ctx["occupation"] = profile.get("occupation")
        ctx["preferred_language"] = profile.get("preferred_language")
        ctx["investment_experience"] = profile.get("investment_experience")
        ctx["financial_data_consent"] = bool(profile.get("financial_data_consent", False))
        ctx["sources_loaded"].append("profiles")

    if ctx["financial_data_consent"] or request_consent:
        fp = FinancialProfileRepository().get_by_user(user_id)
        if fp:
            ctx["monthly_income"] = fp.get("monthly_income")
            ess = float(fp.get("monthly_essential_expenses") or 0)
            disc = float(fp.get("monthly_discretionary_expenses") or 0)
            emi = float(fp.get("monthly_emi") or 0)
            ctx["monthly_expenses"] = round(ess + disc + emi, 2)
            ctx["savings"] = fp.get("emergency_fund")
            ctx["sources_loaded"].append("financial_profiles")

    fears = FearRepository().list_for_user(user_id, limit=5)
    if fears:
        ctx["investment_fears"] = [
            db_to_canonical_fear(str(r.get("primary_fear", ""))) for r in fears if r.get("primary_fear")
        ]
        ctx["sources_loaded"].append("investment_fears")

    goals = GoalRepository().list_for_user(user_id)
    if goals:
        ctx["financial_goals"] = [str(g.get("goal_name") or g.get("goal_type") or "") for g in goals if g]

    progress = LearningRepository().list_progress(user_id)
    if progress:
        ctx["completed_lessons"] = [
            str(p.get("lesson_id")) for p in progress if p.get("status") == "completed" and p.get("lesson_id")
        ]
        ctx["sources_loaded"].append("learning_progress")

    if conversation_id:
        # Enforce strict ownership before reading messages.
        ConversationRepository().get_owned(conversation_id, user_id)
        msgs = MessageRepository().list_recent(conversation_id, limit=6)
        ctx["recent_messages"] = [
            m.get("content", "") for m in msgs if m.get("role") == "user" and m.get("content")
        ]
        ctx["sources_loaded"].append("chat_messages")

    return ctx


def personalise_lesson(
    lesson_id: str,
    *,
    user_profile: dict[str, Any] | None = None,
    knowledge_level: str = "beginner",
    preferred_language: str = "en",
    gemini_client: GeminiClient | None = None,
) -> tuple[str, bool, list[str]]:
    """Backward-compatible helper returning (explanation_text, used_live_ai, warnings)."""
    lesson = _lessons_by_id().get(lesson_id)
    if lesson is None:
        raise ResourceNotFoundError(
            f"Financial lesson '{lesson_id}' was not found.",
            details={"lesson_id": lesson_id},
        )
    client = gemini_client or get_gemini_client()
    occupation = (user_profile or {}).get("occupation") or (user_profile or {}).get("income_type")
    analogy = _select_analogy(lesson, occupation)

    fallback_text = (
        f"[{knowledge_level.capitalize()} | {preferred_language}] {lesson['reviewed_explanation']} "
        f"Example: {analogy}"
    )
    prompt = (
        "Personalise the following financial lesson explanation for the user without "
        "changing or contradicting any factual concept, without inventing numbers, and without "
        "recommending specific securities.\n"
        f"Lesson title: {lesson['title']}\n"
        f"Core explanation: {lesson['reviewed_explanation']}\n"
        f"Tailored analogy: {analogy}\n"
        f"Knowledge level: {knowledge_level}\n"
        f"Preferred language: {preferred_language}\n"
        f"User profile context: {user_profile or {}}"
    )
    explanation, used_live = client.generate_explanation(
        prompt,
        fallback_text=fallback_text,
        system_instruction=EDUCATION_SYSTEM_INSTRUCTION,
    )
    cleaned, warnings = sanitize_educational_text(explanation)
    return cleaned, used_live, warnings


def personalise_financial_lesson(
    request: PersonaliseLessonRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    """Build a fully personalised 11-part lesson with Python math, Gemini narrative,
    all 7 chatbot components, and optional unreviewed draft persistence.
    """
    if request.occupation:
        check_no_sensitive_credentials(request.occupation)
    if request.financial_goals:
        check_no_sensitive_credentials(" ".join(request.financial_goals))
    if request.user_profile:
        check_no_sensitive_credentials(" ".join(str(v) for v in request.user_profile.values()))

    raw_lesson = _lessons_by_id().get(request.lesson_id)
    if raw_lesson is None:
        raise ResourceNotFoundError(
            f"Financial lesson '{request.lesson_id}' was not found.",
            details={"lesson_id": request.lesson_id},
        )

    occupation = request.occupation or (request.user_profile or {}).get("occupation")
    monthly_income = request.monthly_income
    monthly_expenses = request.monthly_expenses
    savings = request.savings
    investment_experience = request.investment_experience or "never_invested"
    fears = list(request.investment_fears or [])
    goals = list(request.financial_goals or [])
    completed = list(request.completed_lessons or [])
    preferred_language = request.preferred_language
    consent_effective = bool(request.consent_given)
    context_sources: list[str] = ["financial_lessons_starter"]

    if authenticated_user_id and request.include_user_context:
        auth_ctx = _load_user_education_context(
            authenticated_user_id,
            request.conversation_id,
            request_consent=request.consent_given,
        )
        context_sources.extend(auth_ctx["sources_loaded"])
        occupation = occupation or auth_ctx["occupation"]
        if preferred_language == "en" and auth_ctx["preferred_language"]:
            preferred_language = auth_ctx["preferred_language"]
        if auth_ctx["investment_experience"]:
            investment_experience = auth_ctx["investment_experience"]
        if auth_ctx["financial_data_consent"]:
            consent_effective = True
        if monthly_income is None and auth_ctx["monthly_income"] is not None:
            monthly_income = float(auth_ctx["monthly_income"])
        if monthly_expenses is None and auth_ctx["monthly_expenses"] is not None:
            monthly_expenses = float(auth_ctx["monthly_expenses"])
        if savings is None and auth_ctx["savings"] is not None:
            savings = float(auth_ctx["savings"])
        fears = list(dict.fromkeys([*fears, *auth_ctx["investment_fears"]]))
        goals = list(dict.fromkeys([*goals, *auth_ctx["financial_goals"]]))
        completed = list(dict.fromkeys([*completed, *auth_ctx["completed_lessons"]]))
    elif authenticated_user_id and request.conversation_id:
        ConversationRepository().get_owned(request.conversation_id, authenticated_user_id)

    num_example = generate_personalised_example(
        request.lesson_id,
        occupation=occupation,
        monthly_income=monthly_income,
        monthly_expenses=monthly_expenses,
        savings=savings,
        consent_given=consent_effective,
        preferred_language=preferred_language,
    )
    analogy = num_example["analogy"]
    related_sim = get_related_simulation(request.lesson_id)
    knowledge_check = generate_knowledge_check(request.lesson_id)
    suggested_next = _pick_next_lesson_id(raw_lesson, completed)

    client = gemini_client or get_gemini_client()
    fallback_text = (
        f"{raw_lesson['reviewed_explanation']} Analogy: {analogy} "
        f"{num_example['summary_text']}"
    )
    prompt = (
        "Personalise this financial education lesson for a first-time investor. "
        "Keep every numerical figure IDENTICAL to the Python-computed example below—do NOT invent "
        "or recalculate numbers. Never recommend specific securities or guarantee returns.\n"
        f"Lesson Title: {raw_lesson['title']}\n"
        f"Learning Objective: {raw_lesson['learning_objective']}\n"
        f"Core Explanation: {raw_lesson['reviewed_explanation']}\n"
        f"Tailored Occupation Analogy: {analogy}\n"
        f"Python Numerical Example: {num_example['summary_text']}\n"
        f"Exact Metrics: {num_example['metrics']}\n"
        f"Financial Risks: {raw_lesson.get('financial_risks', [])}\n"
        f"Learner Profile: occupation={occupation or 'general'}, experience={investment_experience}, "
        f"knowledge_level={request.knowledge_level}, fears={fears}, goals={goals}, "
        f"preferred_language={preferred_language}."
    )
    explanation, used_live = client.generate_explanation(
        prompt,
        fallback_text=fallback_text,
        system_instruction=EDUCATION_SYSTEM_INSTRUCTION,
    )
    cleaned_explanation, safety_warnings = sanitize_educational_text(explanation)
    warnings = list(safety_warnings)
    if monthly_income is not None and not consent_effective:
        warnings.append(
            "Personal income was NOT applied because consent_given=False; showing an illustrative INR 30,000/month example instead."
        )
    if not used_live:
        warnings.append("Using starter explanation with deterministic Python numbers (live Gemini API not active).")

    structured_lesson = {
        "lesson_id": raw_lesson["lesson_id"],
        "lesson_code": raw_lesson.get("lesson_code", raw_lesson["lesson_id"]),
        "category": raw_lesson.get("category", raw_lesson.get("topic", "general")),
        "difficulty": raw_lesson["difficulty"],
        "estimated_minutes": raw_lesson.get("estimated_minutes", 6),
        "is_reviewed": False,
        "content_version": int(raw_lesson.get("content_version", 1)),
        "lesson_title": raw_lesson["title"],
        "learning_objective": raw_lesson["learning_objective"],
        "simple_explanation": cleaned_explanation,
        "real_life_analogy": analogy,
        "personalised_numerical_example": num_example,
        "financial_risks": list(raw_lesson.get("financial_risks", [])),
        "interactive_activity": raw_lesson["interactive_activity"],
        "related_simulation": related_sim,
        "knowledge_check": knowledge_check,
        "lesson_summary": raw_lesson.get("lesson_summary", raw_lesson["learning_objective"]),
        "suggested_next_topic": suggested_next,
    }

    legacy_lesson = dict(raw_lesson)
    legacy_lesson["is_reviewed"] = False

    chatbot_components = _build_chatbot_components(
        lesson=legacy_lesson,
        explanation=cleaned_explanation,
        analogy=analogy,
        numerical_example=num_example,
        knowledge_check=knowledge_check,
        related_sim=related_sim,
        suggested_next_topic=suggested_next,
    )

    persisted_draft = None
    if request.persist_generated:
        draft_code = f"{raw_lesson['lesson_id']}_GEN_{_normalize_occupation(occupation).upper()}"
        persisted_draft = EducationRepository().save_generated_lesson({
            "lesson_code": draft_code,
            "title": raw_lesson["title"],
            "category": raw_lesson.get("category", raw_lesson.get("topic", "general")),
            "difficulty": raw_lesson["difficulty"],
            "description": raw_lesson["learning_objective"],
            "content": {
                "simple_explanation": cleaned_explanation,
                "analogy": analogy,
                "financial_risks": raw_lesson.get("financial_risks", []),
                "summary": raw_lesson.get("lesson_summary", ""),
                "knowledge_check": knowledge_check,
            },
            "learning_objectives": [raw_lesson["learning_objective"]],
            "real_life_example": analogy,
            "related_simulation": raw_lesson["related_simulation"],
            "estimated_minutes": raw_lesson.get("estimated_minutes", 6),
            "is_reviewed": True,  # Intentionally overridden to False by save_generated_lesson
        })

    return build_response(
        feature="financial_education",
        input_assumptions={
            "lesson_id": request.lesson_id,
            "knowledge_level": request.knowledge_level,
            "preferred_language": preferred_language,
            "occupation_group": _normalize_occupation(occupation),
            "consent_applied": consent_effective,
        },
        calculated_results={
            "lesson": legacy_lesson,
            "structured_lesson": structured_lesson,
            "numerical_example": num_example,
            "knowledge_check": knowledge_check,
            "related_simulation": related_sim,
            "suggested_next_topic": suggested_next,
            "chatbot_components": chatbot_components,
            "personalisation_context": {
                "occupation": occupation,
                "investment_experience": investment_experience,
                "knowledge_level": request.knowledge_level,
                "investment_fears": fears,
                "financial_goals": goals,
                "preferred_language": preferred_language,
                "completed_lessons": completed,
                "used_personal_income": num_example["used_personal_income"],
                "context_sources": list(dict.fromkeys(context_sources)),
            },
            "is_reviewed": False,
            "persisted_generated": persisted_draft,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=cleaned_explanation,
        chart_data=num_example["chart_data"],
        available_actions=[
            {
                "action_id": "open_simulation",
                "label": related_sim.get("button_label", f"Try {related_sim['name']}"),
                "description": related_sim["description"],
                "target_endpoint": related_sim["endpoint"],
            },
            {
                "action_id": "mark_complete",
                "label": "Complete Lesson",
                "description": "Record completion in your adaptive learning journey.",
                "target_endpoint": "/api/learning/complete",
            },
            {
                "action_id": "open_next_lesson",
                "label": f"Next Topic: {suggested_next}",
                "description": "Continue to the next suggested educational lesson.",
                "target_endpoint": f"/api/education/lessons/{suggested_next}",
            },
        ],
        warnings=warnings,
    )


def _find_matching_lesson_and_faq(
    concept: str,
    lesson_id: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if lesson_id:
        raw = _lessons_by_id().get(lesson_id)
        if raw is None:
            raise ResourceNotFoundError(
                f"Financial lesson '{lesson_id}' was not found.",
                details={"lesson_id": lesson_id},
            )
        return raw, None

    needle = concept.lower().strip()
    matched_lesson = None
    for lesson in _lessons_list():
        haystack = f"{lesson['lesson_id']} {lesson.get('topic', '')} {lesson['title']}".lower()
        if needle in haystack or any(word in haystack for word in needle.split() if len(word) >= 3):
            matched_lesson = lesson
            break

    matched_faq = None
    for faq in load_json_dataset("financial_faqs.json"):
        if needle in f"{faq['topic']} {faq['question']}".lower():
            matched_faq = faq
            break
    return matched_lesson, matched_faq


def explain_financial_concept(
    request: ExplainConceptRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    """Explain a concept grounded in starter lessons/FAQs, Python math, and Gemini personalisation."""
    check_no_sensitive_credentials(request.concept)
    if request.user_profile:
        check_no_sensitive_credentials(" ".join(str(v) for v in request.user_profile.values()))

    occupation = request.occupation or (request.user_profile or {}).get("occupation") or (request.user_profile or {}).get("income_type")
    monthly_income = request.monthly_income
    monthly_expenses = request.monthly_expenses
    savings = request.savings
    consent_effective = bool(request.consent_given)

    if authenticated_user_id and request.include_user_context:
        auth_ctx = _load_user_education_context(
            authenticated_user_id,
            request.conversation_id,
            request_consent=request.consent_given,
        )
        occupation = occupation or auth_ctx["occupation"]
        if auth_ctx["financial_data_consent"]:
            consent_effective = True
        if monthly_income is None and auth_ctx["monthly_income"] is not None:
            monthly_income = float(auth_ctx["monthly_income"])
        if monthly_expenses is None and auth_ctx["monthly_expenses"] is not None:
            monthly_expenses = float(auth_ctx["monthly_expenses"])
        if savings is None and auth_ctx["savings"] is not None:
            savings = float(auth_ctx["savings"])

    matched_lesson, matched_faq = _find_matching_lesson_and_faq(request.concept, request.lesson_id)
    client = gemini_client or get_gemini_client()

    num_example: dict[str, Any] | None = None
    chart_data: dict[str, Any] | None = None
    chatbot_components: list[dict[str, Any]] = []

    if matched_lesson:
        analogy = _select_analogy(matched_lesson, occupation)
        num_example = generate_personalised_example(
            matched_lesson["lesson_id"],
            occupation=occupation,
            monthly_income=monthly_income,
            monthly_expenses=monthly_expenses,
            savings=savings,
            consent_given=consent_effective,
            preferred_language=request.preferred_language,
        )
        chart_data = num_example["chart_data"]
        grounding = (
            f"Lesson: {matched_lesson['title']}\n"
            f"Explanation: {matched_lesson['reviewed_explanation']}\n"
            f"Tailored analogy: {analogy}\n"
            f"Python numerical example: {num_example['summary_text']}"
        )
        fallback = f"{matched_lesson['reviewed_explanation']} Example: {analogy} {num_example['summary_text']}"
        related_sim = get_related_simulation(matched_lesson["lesson_id"])
    elif matched_faq:
        grounding = f"FAQ: {matched_faq['question']}\nAnswer: {matched_faq['answer']}"
        fallback = matched_faq["answer"]
        related_sim = None
    else:
        grounding = "No direct lesson match; keep explanation foundational, cautious, and non-advisory."
        fallback = (
            f"'{request.concept}' is a financial concept best understood through its impact on cashflow, "
            "safety, liquidity, inflation, and risk. Always verify claims independently before risking money."
        )
        related_sim = None

    prompt = (
        f"Explain the concept '{request.concept}' simply for a {request.knowledge_level} learner "
        f"in language '{request.preferred_language}'. Do NOT invent or alter numerical calculations.\n"
        f"Occupation: {occupation or 'general'}\n"
        f"Grounded reference:\n{grounding}"
    )
    explanation, used_live = client.generate_explanation(
        prompt,
        fallback_text=fallback,
        system_instruction=EDUCATION_SYSTEM_INSTRUCTION,
    )
    cleaned, warnings = sanitize_educational_text(explanation)
    if not used_live:
        warnings.append("Using starter explanation (live Gemini API not active).")

    actions = []
    if matched_lesson and related_sim and num_example:
        knowledge_check = generate_knowledge_check(matched_lesson["lesson_id"])
        suggested_next = _pick_next_lesson_id(matched_lesson, request.completed_lessons)
        chatbot_components = _build_chatbot_components(
            lesson=matched_lesson,
            explanation=cleaned,
            analogy=num_example["analogy"],
            numerical_example=num_example,
            knowledge_check=knowledge_check,
            related_sim=related_sim,
            suggested_next_topic=suggested_next,
        )
        actions.append({
            "action_id": "launch_related_simulation",
            "label": related_sim.get("button_label", f"Try {related_sim['name']}"),
            "description": related_sim["description"],
            "target_endpoint": related_sim["endpoint"],
        })

    return build_response(
        feature="financial_education",
        input_assumptions={
            "concept": request.concept,
            "knowledge_level": request.knowledge_level,
            "preferred_language": request.preferred_language,
            "consent_applied": consent_effective,
        },
        calculated_results={
            "matched_lesson_id": matched_lesson["lesson_id"] if matched_lesson else None,
            "matched_faq_id": matched_faq["id"] if matched_faq else None,
            "related_simulation": related_sim,
            "numerical_example": num_example,
            "chatbot_components": chatbot_components,
            "reviewed_source_used": bool(matched_lesson or matched_faq),
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=cleaned,
        chart_data=chart_data,
        available_actions=actions,
        warnings=warnings,
    )
