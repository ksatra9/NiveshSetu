"""Feature 4 — Financial Emergency Simulator (deterministic 3-timeline engine + Supabase)."""

from decimal import Decimal
from typing import Any
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.data_loader import load_json_dataset
from app.core.financial_calculations import round_inr, to_decimal, to_float_inr
from app.core.scenario_engine import project_monthly_cashflow
from app.database.repositories import FinancialProfileRepository, SimulationRepository
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.emergency import EmergencyBaseParams, EmergencyCompareRequest, EmergencySimulationRequest

ENGINE_VERSION = "2.0.0"

EMERGENCY_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's Financial Emergency Simulator educator. "
    "Strict rules: 1) Explain ONLY the exact Python-computed figures provided. "
    "2) Never invent cash balances, shortfall numbers, or recovery months. "
    "3) Clearly state that unmet funding requirements are NOT automatically treated as loans. "
    "4) Remind users that simulations are virtual and educational only."
)


def list_emergency_scenarios() -> FeatureResponse:
    scenarios = load_json_dataset("emergency_scenarios.json")
    return build_response(
        feature="emergency_simulator",
        input_assumptions={},
        calculated_results={"total_scenarios": len(scenarios), "scenarios": scenarios},
        educational_explanation=(
            f"Explore {len(scenarios)} deterministic emergency scenarios comparing normal financial life, "
            "continuing SIPs unchanged, and safety-based SIP pauses."
        ),
        components=[
            {
                "type": "emergency_scenario_selector",
                "title": "Choose an Emergency Scenario",
                "scenarios": scenarios,
            }
        ],
    )


def _run_three_timelines(
    params: EmergencyBaseParams,
    *,
    scenario_type: str,
    income_fn,
    essential_fn,
    discretionary_fn,
    one_time_shocks: dict[int, Decimal],
    emergency_mask: list[bool],
) -> dict[str, Any]:
    horizon = max(params.horizon_months, params.emergency_duration_months)
    base_income = to_decimal(params.monthly_income)
    base_essential = to_decimal(params.essential_expenses)
    base_discretionary = to_decimal(params.discretionary_expenses)
    base_emi = to_decimal(params.emi)
    base_emis = [base_emi for _ in range(horizon)]
    starting_accessible = round_inr(to_decimal(params.emergency_savings) + to_decimal(params.accessible_cash_savings))

    normal = project_monthly_cashflow(
        months=horizon,
        starting_cash=starting_accessible,
        starting_investments=params.existing_investments,
        monthly_incomes=[base_income for _ in range(horizon)],
        monthly_essential_expenses=[base_essential for _ in range(horizon)],
        monthly_discretionary_expenses=[base_discretionary for _ in range(horizon)],
        monthly_emis=base_emis,
        one_time_shocks={},
        base_monthly_sip=params.monthly_sip,
        pause_sip_when_unsafe=False,
        emergency_months_mask=[False for _ in range(horizon)],
        safety_buffer_months=params.safety_buffer_months,
        annual_investment_return_pct=params.annual_investment_return_pct,
    )

    incomes = [round_inr(income_fn(m)) for m in range(1, horizon + 1)]
    essentials = [round_inr(essential_fn(m)) for m in range(1, horizon + 1)]
    discretionaries = [round_inr(discretionary_fn(m)) for m in range(1, horizon + 1)]

    unchanged = project_monthly_cashflow(
        months=horizon,
        starting_cash=starting_accessible,
        starting_investments=params.existing_investments,
        monthly_incomes=incomes,
        monthly_essential_expenses=essentials,
        monthly_discretionary_expenses=discretionaries,
        monthly_emis=base_emis,
        one_time_shocks=one_time_shocks,
        base_monthly_sip=params.monthly_sip,
        pause_sip_when_unsafe=False,
        emergency_months_mask=emergency_mask,
        safety_buffer_months=params.safety_buffer_months,
        annual_investment_return_pct=params.annual_investment_return_pct,
    )

    paused = project_monthly_cashflow(
        months=horizon,
        starting_cash=starting_accessible,
        starting_investments=params.existing_investments,
        monthly_incomes=incomes,
        monthly_essential_expenses=essentials,
        monthly_discretionary_expenses=discretionaries,
        monthly_emis=base_emis,
        one_time_shocks=one_time_shocks,
        base_monthly_sip=params.monthly_sip,
        pause_sip_when_unsafe=True,
        emergency_months_mask=emergency_mask,
        safety_buffer_months=params.safety_buffer_months,
        annual_investment_return_pct=params.annual_investment_return_pct,
    )

    monthly_obligation = base_essential + base_emi
    coverage_months = (
        round(float(starting_accessible / monthly_obligation), 2)
        if monthly_obligation > 0
        else None
    )
    cash_preserved = to_float_inr(
        to_decimal(paused["ending_accessible_cash"]) - to_decimal(unchanged["ending_accessible_cash"])
    )
    investment_contrib_diff = to_float_inr(
        to_decimal(unchanged["total_sip_contributed"]) - to_decimal(paused["total_sip_contributed"])
    )

    chart_data = {
        "labels": [f"Month {m}" for m in range(1, horizon + 1)],
        "series": {
            "normal_accessible_cash": [p["accessible_cash_balance"] for p in normal["monthly_timeline"]],
            "unchanged_sip_accessible_cash": [p["accessible_cash_balance"] for p in unchanged["monthly_timeline"]],
            "safety_sip_pause_accessible_cash": [p["accessible_cash_balance"] for p in paused["monthly_timeline"]],
            "virtual_investments_unchanged": [p["virtual_investment_corpus"] for p in unchanged["monthly_timeline"]],
            "virtual_investments_paused": [p["virtual_investment_corpus"] for p in paused["monthly_timeline"]],
        },
    }

    return {
        "engine_version": ENGINE_VERSION,
        "scenario_type": scenario_type,
        "starting_accessible_savings": to_float_inr(starting_accessible),
        "initial_emergency_fund_coverage_months": coverage_months,
        "emergency_fund_depletion_month_unchanged": unchanged["first_insufficient_cash_month"],
        "emergency_fund_depletion_month_paused": paused["first_insufficient_cash_month"],
        "remaining_accessible_savings_unchanged": max(0.0, unchanged["ending_accessible_cash"]),
        "remaining_accessible_savings_paused": max(0.0, paused["ending_accessible_cash"]),
        "investment_contribution_difference": investment_contrib_diff,
        "shortfall_is_automatic_loan": False,
        "accessible_cash_vs_investments_note": (
            "Accessible emergency cash is tracked strictly separately from virtual investment corpus. "
            "Unmet funding shortfalls are flagged separately and NOT automatically treated as loans."
        ),
        "cash_preserved_by_pausing_sip": cash_preserved,
        "sip_paused_months": paused["sip_paused_months"],
        "safety_buffer_months": params.safety_buffer_months,
        "timelines": {
            "normal_financial_life": normal,
            "emergency_unchanged_sip": unchanged,
            "emergency_safety_sip_pause": paused,
        },
        "chart_data": chart_data,
    }


def simulate_job_loss(params: EmergencyBaseParams) -> dict[str, Any]:
    dur = params.emergency_duration_months
    horizon = max(params.horizon_months, dur)
    mask = [m <= dur for m in range(1, horizon + 1)]
    return _run_three_timelines(
        params,
        scenario_type="job_loss",
        income_fn=lambda m: Decimal("0") if m <= dur else to_decimal(params.monthly_income),
        essential_fn=lambda m: to_decimal(params.essential_expenses),
        discretionary_fn=lambda m: to_decimal(params.discretionary_expenses),
        one_time_shocks={1: to_decimal(params.emergency_cost)} if params.emergency_cost > 0 else {},
        emergency_mask=mask,
    )


def simulate_medical_emergency(params: EmergencyBaseParams) -> dict[str, Any]:
    horizon = max(params.horizon_months, params.emergency_duration_months)
    cost = to_decimal(params.emergency_cost if params.emergency_cost > 0 else 75000)
    mask = [m == 1 for m in range(1, horizon + 1)]
    return _run_three_timelines(
        params,
        scenario_type="medical_emergency",
        income_fn=lambda m: to_decimal(params.monthly_income),
        essential_fn=lambda m: to_decimal(params.essential_expenses),
        discretionary_fn=lambda m: to_decimal(params.discretionary_expenses),
        one_time_shocks={1: cost},
        emergency_mask=mask,
    )


def simulate_salary_reduction(params: EmergencyBaseParams) -> dict[str, Any]:
    dur = params.emergency_duration_months
    horizon = max(params.horizon_months, dur)
    cut_factor = Decimal("1") - (to_decimal(params.salary_cut_pct) / Decimal("100"))
    mask = [m <= dur for m in range(1, horizon + 1)]
    return _run_three_timelines(
        params,
        scenario_type="salary_reduction",
        income_fn=lambda m: to_decimal(params.monthly_income) * cut_factor if m <= dur else to_decimal(params.monthly_income),
        essential_fn=lambda m: to_decimal(params.essential_expenses),
        discretionary_fn=lambda m: to_decimal(params.discretionary_expenses),
        one_time_shocks={1: to_decimal(params.emergency_cost)} if params.emergency_cost > 0 else {},
        emergency_mask=mask,
    )


def simulate_inflation(params: EmergencyBaseParams) -> dict[str, Any]:
    dur = params.emergency_duration_months
    horizon = max(params.horizon_months, dur)
    infl_factor = Decimal("1") + (to_decimal(params.inflation_shock_pct) / Decimal("100"))
    mask = [m <= dur for m in range(1, horizon + 1)]
    return _run_three_timelines(
        params,
        scenario_type="inflation",
        income_fn=lambda m: to_decimal(params.monthly_income),
        essential_fn=lambda m: to_decimal(params.essential_expenses) * infl_factor if m <= dur else to_decimal(params.essential_expenses),
        discretionary_fn=lambda m: to_decimal(params.discretionary_expenses),
        one_time_shocks={1: to_decimal(params.emergency_cost)} if params.emergency_cost > 0 else {},
        emergency_mask=mask,
    )


def simulate_unexpected_expense(params: EmergencyBaseParams) -> dict[str, Any]:
    horizon = max(params.horizon_months, params.emergency_duration_months)
    cost = to_decimal(params.emergency_cost if params.emergency_cost > 0 else 30000)
    mask = [m == 1 for m in range(1, horizon + 1)]
    return _run_three_timelines(
        params,
        scenario_type="unexpected_expense",
        income_fn=lambda m: to_decimal(params.monthly_income),
        essential_fn=lambda m: to_decimal(params.essential_expenses),
        discretionary_fn=lambda m: to_decimal(params.discretionary_expenses),
        one_time_shocks={1: cost},
        emergency_mask=mask,
    )


def simulate_business_income_reduction(params: EmergencyBaseParams) -> dict[str, Any]:
    dur = params.emergency_duration_months
    horizon = max(params.horizon_months, dur)
    cut_factor = Decimal("1") - (to_decimal(params.business_cut_pct) / Decimal("100"))
    mask = [m <= dur for m in range(1, horizon + 1)]
    return _run_three_timelines(
        params,
        scenario_type="business_income_reduction",
        income_fn=lambda m: to_decimal(params.monthly_income) * cut_factor if m <= dur else to_decimal(params.monthly_income),
        essential_fn=lambda m: to_decimal(params.essential_expenses),
        discretionary_fn=lambda m: to_decimal(params.discretionary_expenses),
        one_time_shocks={1: to_decimal(params.emergency_cost)} if params.emergency_cost > 0 else {},
        emergency_mask=mask,
    )


def simulate_combined_crisis(params: EmergencyBaseParams) -> dict[str, Any]:
    dur = params.emergency_duration_months
    horizon = max(params.horizon_months, dur)
    cut_factor = Decimal("1") - (to_decimal(params.salary_cut_pct) / Decimal("100"))
    infl_factor = Decimal("1") + (to_decimal(params.inflation_shock_pct) / Decimal("100"))
    cost = to_decimal(params.emergency_cost if params.emergency_cost > 0 else 60000)
    mask = [m <= dur for m in range(1, horizon + 1)]
    return _run_three_timelines(
        params,
        scenario_type="combined_crisis",
        income_fn=lambda m: to_decimal(params.monthly_income) * cut_factor if m <= dur else to_decimal(params.monthly_income),
        essential_fn=lambda m: to_decimal(params.essential_expenses) * infl_factor if m <= dur else to_decimal(params.essential_expenses),
        discretionary_fn=lambda m: to_decimal(params.discretionary_expenses),
        one_time_shocks={1: cost},
        emergency_mask=mask,
    )


_SCENARIO_DISPATCH = {
    "job_loss": simulate_job_loss,
    "medical_emergency": simulate_medical_emergency,
    "salary_reduction": simulate_salary_reduction,
    "inflation": simulate_inflation,
    "unexpected_expense": simulate_unexpected_expense,
    "business_income_reduction": simulate_business_income_reduction,
    "combined_crisis": simulate_combined_crisis,
}


def _build_emergency_components(
    request: EmergencyBaseParams,
    result: dict[str, Any],
    chart_data: dict[str, Any],
    comparisons: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    unchanged = result["timelines"]["emergency_unchanged_sip"]
    paused = result["timelines"]["emergency_safety_sip_pause"]
    scenarios = load_json_dataset("emergency_scenarios.json")

    return validate_safe_components([
        {"type": "emergency_scenario_selector", "selected": result["scenario_type"], "scenarios": [s["id"] for s in scenarios]},
        {"type": "emergency_duration_slider", "min": 1, "max": 24, "value": request.emergency_duration_months},
        {
            "type": "financial_input_form",
            "fields": {
                "monthly_income": request.monthly_income,
                "essential_expenses": request.essential_expenses,
                "discretionary_expenses": request.discretionary_expenses,
                "emi": request.emi,
                "emergency_savings": request.emergency_savings,
                "accessible_cash_savings": request.accessible_cash_savings,
                "monthly_sip": request.monthly_sip,
            },
        },
        {
            "type": "emergency_fund_metric_card",
            "coverage_months": result["initial_emergency_fund_coverage_months"],
            "starting_accessible_savings": result["starting_accessible_savings"],
            "cash_preserved_by_pausing_sip": result["cash_preserved_by_pausing_sip"],
            "safety_buffer_months": result["safety_buffer_months"],
        },
        {"type": "three_line_cashflow_chart", "title": "Three-Timeline Accessible Cash (INR)", "chart_data": chart_data},
        {
            "type": "funding_shortfall_warning",
            "has_shortfall": unchanged["max_funding_shortfall"] > 0 or paused["max_funding_shortfall"] > 0,
            "unchanged_max_shortfall": unchanged["max_funding_shortfall"],
            "paused_max_shortfall": paused["max_funding_shortfall"],
            "depletion_month_unchanged": unchanged["first_insufficient_cash_month"],
            "note": "Funding shortfalls represent unmet cash needs, NOT automatic loans.",
        },
        {
            "type": "scenario_comparison_table",
            "rows": comparisons or [
                {
                    "scenario_type": result["scenario_type"],
                    "unchanged_sip_max_shortfall": unchanged["max_funding_shortfall"],
                    "paused_sip_max_shortfall": paused["max_funding_shortfall"],
                    "cash_preserved_by_pausing_sip": result["cash_preserved_by_pausing_sip"],
                }
            ],
        },
    ])


def run_emergency_simulation(
    request: EmergencySimulationRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    fp_snapshot: dict[str, Any] = {}
    if authenticated_user_id:
        fp_snapshot = FinancialProfileRepository().get_by_user(authenticated_user_id) or {}

    result = _SCENARIO_DISPATCH[request.emergency_type](request)
    chart_data = result.pop("chart_data")
    unchanged = result["timelines"]["emergency_unchanged_sip"]
    paused = result["timelines"]["emergency_safety_sip_pause"]

    client = gemini_client or get_gemini_client()
    fallback = (
        f"In the '{request.emergency_type}' scenario, your initial emergency fund covers "
        f"{result['initial_emergency_fund_coverage_months']} months of essential bills and EMI. "
        f"Pausing SIPs for safety preserved INR {result['cash_preserved_by_pausing_sip']:,.2f} in accessible cash "
        f"(max shortfall unchanged SIP: INR {unchanged['max_funding_shortfall']:,.2f} vs "
        f"safety pause: INR {paused['max_funding_shortfall']:,.2f}). "
        "Unmet funding shortfalls are tracked separately and are NOT automatically treated as loans."
    )
    explanation, used_live = client.generate_explanation(
        f"Explain in '{request.preferred_language}' without altering numbers:\n{fallback}",
        fallback_text=fallback,
        system_instruction=EMERGENCY_SYSTEM_INSTRUCTION,
    )
    warnings = [
        "Investments are separated from accessible emergency cash because selling volatile assets during crises risks losses.",
        "Unmet funding requirements are NOT automatically treated as loans.",
    ]
    if not used_live:
        warnings.append("Using deterministic summary explanation (live Gemini API not active).")

    components = _build_emergency_components(request, result, chart_data)
    persisted = None
    if authenticated_user_id:
        persisted = SimulationRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "simulation_type": "financial_emergency",
                "scenario_type": request.emergency_type,
                "title": f"Emergency Simulation: {request.emergency_type.replace('_', ' ').title()}",
                "input_parameters": request.model_dump(),
                "financial_profile_snapshot": fp_snapshot,
                "simulation_results": {
                    "coverage_months": result["initial_emergency_fund_coverage_months"],
                    "cash_preserved_by_pausing_sip": result["cash_preserved_by_pausing_sip"],
                    "unchanged_max_shortfall": unchanged["max_funding_shortfall"],
                    "paused_max_shortfall": paused["max_funding_shortfall"],
                    "depletion_month_unchanged": unchanged["first_insufficient_cash_month"],
                },
                "chart_data": chart_data,
                "ai_explanation": explanation,
                "assumptions": {"safety_buffer_months": request.safety_buffer_months, "shortfall_is_loan": False},
                "warnings": warnings,
                "engine_version": ENGINE_VERSION,
            },
        )

    return build_response(
        feature="emergency_simulator",
        input_assumptions=request.model_dump(),
        calculated_results={
            **result,
            "persisted_simulation": persisted,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=chart_data,
        components=components,
        suggested_questions=[
            "Compare job loss vs medical emergency vs business slowdown",
            "How many months of emergency buffer should I aim for?",
        ],
        available_actions=[
            {
                "action_id": "compare_all_scenarios",
                "label": "Compare Multiple Scenarios",
                "description": "See which emergency hurts your cashflow most.",
                "target_endpoint": "/api/emergency/compare",
            }
        ],
        warnings=warnings,
    )


def compare_emergency_scenarios(
    request: EmergencyCompareRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    summaries = []
    first_result = None
    first_chart = None
    for s_type in request.scenario_types:
        sim = _SCENARIO_DISPATCH[s_type](request)
        if first_result is None:
            first_chart = sim["chart_data"]
            first_result = sim
        unchanged = sim["timelines"]["emergency_unchanged_sip"]
        paused = sim["timelines"]["emergency_safety_sip_pause"]
        summaries.append({
            "scenario_type": s_type,
            "initial_coverage_months": sim["initial_emergency_fund_coverage_months"],
            "unchanged_sip_max_shortfall": unchanged["max_funding_shortfall"],
            "paused_sip_max_shortfall": paused["max_funding_shortfall"],
            "first_insufficient_month_unchanged": unchanged["first_insufficient_cash_month"],
            "cash_preserved_by_pausing_sip": sim["cash_preserved_by_pausing_sip"],
            "recovery_months_paused": paused["recovery_timeline_months_to_buffer"],
        })

    worst = max(summaries, key=lambda x: x["unchanged_sip_max_shortfall"])
    fallback = (
        f"Compared {len(summaries)} emergency scenarios. The toughest cashflow stress is "
        f"'{worst['scenario_type']}' with a max shortfall of INR {worst['unchanged_sip_max_shortfall']:,.2f} "
        "if SIPs remain unchanged."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Summarise in '{request.preferred_language}' without changing numbers: {summaries}",
        fallback_text=fallback,
        system_instruction=EMERGENCY_SYSTEM_INSTRUCTION,
    )
    chart_data = {
        "labels": [s["scenario_type"] for s in summaries],
        "series": {
            "unchanged_sip_max_shortfall": [s["unchanged_sip_max_shortfall"] for s in summaries],
            "paused_sip_max_shortfall": [s["paused_sip_max_shortfall"] for s in summaries],
            "cash_preserved_by_pausing_sip": [s["cash_preserved_by_pausing_sip"] for s in summaries],
        },
    }
    components = _build_emergency_components(request, first_result, first_chart, comparisons=summaries) if first_result else []

    if authenticated_user_id:
        SimulationRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "simulation_type": "financial_emergency",
                "scenario_type": "comparison",
                "title": f"Emergency Comparison ({len(summaries)} scenarios)",
                "input_parameters": request.model_dump(),
                "simulation_results": {"comparisons": summaries, "highest_stress_scenario": worst["scenario_type"]},
                "chart_data": chart_data,
                "ai_explanation": explanation,
                "engine_version": ENGINE_VERSION,
            },
        )

    return build_response(
        feature="emergency_simulator",
        input_assumptions=request.model_dump(),
        calculated_results={
            "engine_version": ENGINE_VERSION,
            "comparisons": summaries,
            "highest_stress_scenario": worst["scenario_type"],
            "chatbot_components": components,
        },
        educational_explanation=explanation,
        chart_data=chart_data,
        components=components,
        warnings=[] if used_live else ["Using deterministic summary explanation (live Gemini API not active)."],
    )


def get_emergency_history(user_id: str, *, limit: int = 20) -> FeatureResponse:
    rows = SimulationRepository().list_for_user(user_id, simulation_type="financial_emergency", limit=limit)
    return build_response(
        feature="emergency_simulator",
        input_assumptions={"limit": limit},
        calculated_results={"history": rows, "total_records": len(rows)},
        educational_explanation=f"Retrieved {len(rows)} saved financial emergency simulation(s).",
    )
