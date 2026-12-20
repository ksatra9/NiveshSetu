"""Feature 9 — Financial Goal Planning (deterministic inflation-adjusted math + Supabase CRUD)."""

from decimal import Decimal
from typing import Any
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.exceptions import InvalidInputError
from app.core.financial_calculations import (
    adjust_for_inflation,
    estimate_months_to_goal,
    future_value_lumpsum,
    future_value_sip,
    monthly_rate_from_annual_pct,
    required_monthly_sip,
    round_inr,
    to_decimal,
    to_float_inr,
)
from app.core.safety_rules import STANDARD_DISCLAIMERS
from app.database.repositories import GoalRepository, SimulationRepository
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.goals import (
    GoalCompareRequest,
    GoalCreateRequest,
    GoalSimulateRequest,
    GoalUpdateRequest,
)

ENGINE_VERSION = "2.0.0"

GOAL_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's Financial Goal Planning educator. "
    "Strict rules: 1) Explain ONLY the exact Python-computed figures provided. "
    "2) Never guarantee goal completion or investment returns. "
    "3) Always ask for explicit user confirmation before creating or modifying a saved goal."
)


def calculate_goal_cost(
    target_amount: float | Decimal,
    assumed_inflation_pct: float | Decimal,
    target_duration_years: float | Decimal,
) -> dict[str, float]:
    future_cost = adjust_for_inflation(target_amount, assumed_inflation_pct, target_duration_years)
    return {
        "present_goal_cost": to_float_inr(target_amount),
        "future_inflation_adjusted_cost": to_float_inr(future_cost),
        "inflation_impact": to_float_inr(future_cost - to_decimal(target_amount)),
    }


calculate_future_goal_cost = calculate_goal_cost


def calculate_required_contribution(
    future_goal_cost: float | Decimal,
    existing_savings: float | Decimal,
    hypothetical_return_pct: float | Decimal,
    target_duration_years: float | Decimal,
) -> float:
    months = max(1, int(round(float(target_duration_years) * 12)))
    req = required_monthly_sip(future_goal_cost, existing_savings, hypothetical_return_pct, months)
    return to_float_inr(req)


def calculate_goal_funding_gap(
    future_goal_cost: float | Decimal,
    projected_corpus: float | Decimal,
) -> dict[str, Any]:
    cost = to_decimal(future_goal_cost)
    proj = to_decimal(projected_corpus)
    gap = round_inr(max(Decimal("0.00"), cost - proj))
    surplus = round_inr(max(Decimal("0.00"), proj - cost))
    return {"funding_gap": to_float_inr(gap), "projected_surplus": to_float_inr(surplus), "on_track": gap == Decimal("0.00")}


def estimate_goal_completion(
    future_goal_cost: float | Decimal,
    existing_savings: float | Decimal,
    monthly_contribution: float | Decimal,
    hypothetical_return_pct: float | Decimal,
    target_duration_years: float | Decimal,
    monthly_income: float | None = None,
    monthly_expenses: float | None = None,
) -> dict[str, Any]:
    months = max(1, int(round(float(target_duration_years) * 12)))
    fv_existing = future_value_lumpsum(existing_savings, hypothetical_return_pct, months)
    fv_sip = future_value_sip(monthly_contribution, hypothetical_return_pct, months)
    projected_total = round_inr(fv_existing + fv_sip)
    total_contrib = round_inr(to_decimal(existing_savings) + to_decimal(monthly_contribution) * Decimal(months))
    hyp_growth = round_inr(projected_total - total_contrib)
    gap_info = calculate_goal_funding_gap(future_goal_cost, projected_total)

    completion_months = estimate_months_to_goal(
        to_decimal(future_goal_cost), existing_savings, monthly_contribution, hypothetical_return_pct
    )
    req_monthly = required_monthly_sip(to_decimal(future_goal_cost), existing_savings, hypothetical_return_pct, months)

    affordability = None
    if monthly_income:
        ratio = round(float(req_monthly / to_decimal(monthly_income) * Decimal("100")), 2)
        surplus = (monthly_income - monthly_expenses) if monthly_expenses is not None else None
        feasible = True if surplus is None else float(req_monthly) <= max(0.0, surplus)
        label = "comfortable" if ratio <= 20 else ("moderate_stretch" if ratio <= 35 else "high_stretch")
        affordability = {
            "required_sip_pct_of_income": ratio,
            "affordability_rating": label,
            "monthly_surplus_inr": round(surplus, 2) if surplus is not None else None,
            "feasible_within_surplus": feasible,
        }

    r_m = monthly_rate_from_annual_pct(hypothetical_return_pct)
    bal = to_decimal(existing_savings)
    pmt = to_decimal(monthly_contribution)
    labels: list[str] = []
    projected_curve: list[float] = []
    target_line: list[float] = []
    goal_cost = to_decimal(future_goal_cost)

    for m in range(1, months + 1):
        bal = max(Decimal("0.00"), bal * (Decimal("1") + r_m) + pmt)
        if m % 12 == 0 or m == months:
            labels.append(f"Month {m}")
            projected_curve.append(to_float_inr(bal))
            target_line.append(to_float_inr(goal_cost))

    return {
        "target_months": months,
        "total_contributions": to_float_inr(total_contrib),
        "projected_corpus_at_target": to_float_inr(projected_total),
        "hypothetical_investment_growth": to_float_inr(hyp_growth),
        **gap_info,
        "required_monthly_contribution": to_float_inr(req_monthly),
        "estimated_completion_months": completion_months,
        "estimated_completion_years": round(completion_months / 12.0, 2) if completion_months is not None else None,
        "is_goal_reachable_in_50y": completion_months is not None,
        "affordability": affordability,
        "chart_data": {
            "labels": labels,
            "series": {
                "projected_corpus": projected_curve,
                "inflation_adjusted_target": target_line,
            },
        },
    }


def _build_goal_components(
    *,
    request: GoalSimulateRequest,
    cost_info: dict[str, float],
    est: dict[str, Any],
    chart_data: dict[str, Any],
    comparisons: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    progress_pct = round(
        min(100.0, (request.existing_savings / max(cost_info["future_inflation_adjusted_cost"], 1.0)) * 100.0), 2
    )
    return validate_safe_components([
        {"type": "goal_selection_card", "goal_type": request.goal_type, "goal_name": request.goal_name or request.goal_type.replace("_", " ").title()},
        {"type": "goal_amount_input", "present_target": request.target_amount, "future_target": cost_info["future_inflation_adjusted_cost"]},
        {"type": "target_date_selector", "duration_years": request.target_duration_years},
        {"type": "monthly_contribution_slider", "value": request.monthly_contribution, "recommended": est["required_monthly_contribution"]},
        {"type": "goal_progress_indicator", "existing_savings": request.existing_savings, "progress_pct": progress_pct},
        {"type": "funding_gap_metric", "funding_gap": est["funding_gap"], "on_track": est["on_track"]},
        {"type": "financial_growth_chart", "title": "Projected Goal Corpus vs Inflation-Adjusted Target", "chart_data": chart_data},
        {"type": "alternative_timeline_comparison", "rows": comparisons or []},
    ])


def simulate_goal_plan(
    request: GoalSimulateRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    cost_info = calculate_goal_cost(
        request.target_amount, request.assumed_inflation_pct, request.target_duration_years
    )
    est = estimate_goal_completion(
        cost_info["future_inflation_adjusted_cost"],
        request.existing_savings,
        request.monthly_contribution,
        request.hypothetical_return_pct,
        request.target_duration_years,
        monthly_income=request.monthly_income,
        monthly_expenses=request.monthly_expenses,
    )
    chart_data = est.pop("chart_data")
    goal_title = request.goal_name or request.goal_type.replace("_", " ").title()

    fallback = (
        f"For '{goal_title}', today's INR {request.target_amount:,.2f} goal adjusts to "
        f"INR {cost_info['future_inflation_adjusted_cost']:,.2f} in {request.target_duration_years} years "
        f"at {request.assumed_inflation_pct}% inflation. Reaching it on time requires "
        f"INR {est['required_monthly_contribution']:,.2f}/month (at a hypothetical, non-guaranteed "
        f"{request.hypothetical_return_pct}% annual return). With your planned "
        f"INR {request.monthly_contribution:,.2f}/month, the funding gap is INR {est['funding_gap']:,.2f}."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Explain clearly in '{request.preferred_language}' without altering numbers or guaranteeing goal completion: {fallback}",
        fallback_text=fallback,
        system_instruction=GOAL_SYSTEM_INSTRUCTION,
    )
    warnings = [STANDARD_DISCLAIMERS["no_guarantee"], "Goal completion is never guaranteed; review progress annually."]
    if not est["is_goal_reachable_in_50y"]:
        warnings.append("Under current contribution and return assumptions, this goal is not reachable within 50 years.")
    if not used_live:
        warnings.append("Using deterministic summary explanation (live Gemini API not active).")

    components = _build_goal_components(request=request, cost_info=cost_info, est=est, chart_data=chart_data)

    persisted = None
    if authenticated_user_id:
        persisted = SimulationRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "simulation_type": "goal_planning",
                "scenario_type": request.goal_type,
                "title": f"Goal Plan: {goal_title}",
                "input_parameters": request.model_dump(),
                "simulation_results": {"goal_cost": cost_info, "projection": est},
                "chart_data": chart_data,
                "ai_explanation": explanation,
                "warnings": warnings,
                "engine_version": ENGINE_VERSION,
            },
        )

    return build_response(
        feature="goal_planning",
        input_assumptions=request.model_dump(),
        calculated_results={
            "engine_version": ENGINE_VERSION,
            "goal_type": request.goal_type,
            "goal_name": goal_title,
            "goal_cost": cost_info,
            "projection": est,
            "persisted_simulation": persisted,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=chart_data,
        components=components,
        warnings=warnings,
    )


def compare_goal_scenarios(
    request: GoalCompareRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    cost_info = calculate_goal_cost(
        request.target_amount, request.assumed_inflation_pct, request.target_duration_years
    )
    future_cost = cost_info["future_inflation_adjusted_cost"]
    base_req_sip = calculate_required_contribution(
        future_cost, request.existing_savings, request.hypothetical_return_pct, request.target_duration_years
    )

    contributions = request.alternative_monthly_contributions or [
        request.monthly_contribution,
        round(request.monthly_contribution * 1.25, 2),
        base_req_sip,
    ]
    unique_contribs = sorted({round(float(c), 2) for c in contributions if c >= 0})

    # Always include no-return (0%), conservative, moderate, and downside (-2%) when defaults used
    return_rates = request.alternative_return_rates or [-2.0, 0.0, 6.0, request.hypothetical_return_pct]
    unique_rates = sorted({round(float(r), 2) for r in return_rates})

    contrib_scenarios = []
    for c in unique_contribs:
        est = estimate_goal_completion(
            future_cost, request.existing_savings, c, request.hypothetical_return_pct, request.target_duration_years
        )
        est.pop("chart_data")
        contrib_scenarios.append({"monthly_contribution": c, **est})

    rate_scenarios = []
    for r in unique_rates:
        est = estimate_goal_completion(
            future_cost, request.existing_savings, request.monthly_contribution, r, request.target_duration_years
        )
        est.pop("chart_data")
        rate_scenarios.append({"hypothetical_return_pct": r, **est})

    fallback = (
        f"Compared {len(contrib_scenarios)} contribution levels and {len(rate_scenarios)} hypothetical "
        f"return scenarios (including zero and negative returns when relevant) against INR {future_cost:,.2f}. "
        f"Baseline required monthly SIP: INR {base_req_sip:,.2f}."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Summarise in '{request.preferred_language}' without guaranteeing returns: {fallback}",
        fallback_text=fallback,
        system_instruction=GOAL_SYSTEM_INSTRUCTION,
    )
    chart_data = {
        "labels": [f"INR {int(s['monthly_contribution'])}" for s in contrib_scenarios],
        "series": {
            "projected_corpus": [s["projected_corpus_at_target"] for s in contrib_scenarios],
            "funding_gap": [s["funding_gap"] for s in contrib_scenarios],
        },
    }
    base_est = estimate_goal_completion(
        future_cost, request.existing_savings, request.monthly_contribution, request.hypothetical_return_pct, request.target_duration_years
    )
    base_est.pop("chart_data")
    components = _build_goal_components(
        request=request, cost_info=cost_info, est=base_est, chart_data=chart_data, comparisons=rate_scenarios
    )

    if authenticated_user_id:
        SimulationRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "simulation_type": "goal_planning",
                "scenario_type": f"compare_{request.goal_type}",
                "title": f"Goal Scenario Comparison: {request.goal_type}",
                "input_parameters": request.model_dump(),
                "simulation_results": {
                    "goal_cost": cost_info,
                    "contribution_scenarios": contrib_scenarios,
                    "return_rate_scenarios": rate_scenarios,
                },
                "chart_data": chart_data,
                "ai_explanation": explanation,
                "engine_version": ENGINE_VERSION,
            },
        )

    return build_response(
        feature="goal_planning",
        input_assumptions=request.model_dump(),
        calculated_results={
            "engine_version": ENGINE_VERSION,
            "goal_cost": cost_info,
            "baseline_required_monthly_contribution": base_req_sip,
            "contribution_scenarios": contrib_scenarios,
            "return_rate_scenarios": rate_scenarios,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=chart_data,
        components=components,
        warnings=[STANDARD_DISCLAIMERS["no_guarantee"]],
    )


# --- Authenticated Supabase CRUD ---

def create_financial_goal(user_id: str, request: GoalCreateRequest) -> FeatureResponse:
    row = GoalRepository().create(user_id, request.model_dump(exclude_none=True))
    return build_response(
        feature="goal_planning",
        input_assumptions=request.model_dump(),
        calculated_results={"goal": row},
        educational_explanation=f"Saved goal '{row['goal_name']}' (target INR {float(row['target_amount']):,.2f}).",
        is_simulation=False,
    )


def list_financial_goals(user_id: str) -> FeatureResponse:
    rows = GoalRepository().list_for_user(user_id)
    return build_response(
        feature="goal_planning",
        input_assumptions={},
        calculated_results={"goals": rows, "total_goals": len(rows)},
        educational_explanation=f"Retrieved {len(rows)} saved financial goal(s).",
        is_simulation=False,
    )


def update_goal_progress(user_id: str, goal_id: str, request: GoalUpdateRequest) -> FeatureResponse:
    patch = request.model_dump(exclude_none=True)
    if not patch:
        raise InvalidInputError("At least one field must be provided to update a goal.")
    row = GoalRepository().update_owned(goal_id, user_id, patch)
    return build_response(
        feature="goal_planning",
        input_assumptions={"goal_id": goal_id, **patch},
        calculated_results={"goal": row},
        educational_explanation=f"Updated financial goal '{row['goal_name']}'.",
        is_simulation=False,
    )


def delete_financial_goal(user_id: str, goal_id: str) -> FeatureResponse:
    deleted = GoalRepository().delete_owned(goal_id, user_id)
    return build_response(
        feature="goal_planning",
        input_assumptions={"goal_id": goal_id},
        calculated_results={"deleted": deleted, "goal_id": goal_id},
        educational_explanation="Deleted financial goal from your profile.",
        is_simulation=False,
    )
