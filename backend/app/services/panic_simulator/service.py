"""Feature 5 — Investment Panic Simulator (deterministic market volatility & recovery math + Supabase)."""

from decimal import Decimal
from typing import Any
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.financial_calculations import (
    calculate_loss_amount_and_pct,
    monthly_rate_from_annual_pct,
    recovery_gain_required_pct,
    round_inr,
    to_decimal,
    to_float_inr,
)
from app.core.safety_rules import STANDARD_DISCLAIMERS
from app.database.repositories import SimulationRepository
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.panic import PanicCompareRequest, PanicDecisionRequest, PanicSimulateRequest

ENGINE_VERSION = "2.0.0"

PANIC_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's calm behavioural-finance educator for the Investment Panic Simulator. "
    "Strict rules: 1) Explain volatility, unrealised vs realised loss, and asymmetric recovery math clearly. "
    "2) NEVER assume markets always recover. "
    "3) NEVER label selling or holding as automatically right—always tie discussion to liquidity, goals, and risk tolerance. "
    "4) Use ONLY the exact Python-computed figures provided."
)

# 5 hypothetical annualised path rates (illustrative only, NEVER guaranteed)
_MARKET_PATHS: dict[str, dict[str, Any]] = {
    "fast_recovery": {
        "label": "Fast Recovery",
        "assumed_annual_return_pct": 28.0,
        "description": "Hypothetical sharp rebound path (illustrative only; not guaranteed).",
    },
    "slow_recovery": {
        "label": "Slow Recovery",
        "assumed_annual_return_pct": 12.0,
        "description": "Gradual multi-year recovery path (illustrative only; not guaranteed).",
    },
    "partial_recovery": {
        "label": "Partial Recovery",
        "assumed_annual_return_pct": 6.0,
        "description": "Modest rebound that may still remain below the prior peak for an extended period.",
    },
    "sideways_market": {
        "label": "Sideways Market",
        "assumed_annual_return_pct": 1.0,
        "description": "Prolonged flat market with minimal gains.",
    },
    "further_decline": {
        "label": "Further Decline",
        "assumed_annual_return_pct": -12.0,
        "description": "Continued downturn testing liquidity and patience.",
    },
}


def calculate_portfolio_loss(initial_value: float | Decimal, crash_percentage: int | float) -> dict[str, float]:
    initial = to_decimal(initial_value)
    crashed = round_inr(initial * (Decimal("1") - to_decimal(crash_percentage) / Decimal("100")))
    loss_amt, loss_pct = calculate_loss_amount_and_pct(initial, crashed)
    return {
        "initial_value": to_float_inr(initial),
        "crashed_value": to_float_inr(crashed),
        "loss_amount": to_float_inr(loss_amt),
        "percentage_loss": float(loss_pct),
        "unrealised_loss": to_float_inr(loss_amt),
    }


def calculate_recovery_requirement(crash_percentage: int | float) -> dict[str, float]:
    required = recovery_gain_required_pct(crash_percentage)
    return {
        "crash_percentage": float(crash_percentage),
        "required_gain_pct_to_recover": float(required),
    }


# Required alias
calculate_required_recovery = calculate_recovery_requirement


def simulate_market_paths(
    crashed_value: float | Decimal,
    decision: str = "continue_holding",
    *,
    additional_investment: float | Decimal = 0,
    monthly_sip: float | Decimal = 0,
    horizon_months: int = 24,
    transaction_cost_pct: float = 0.0,
) -> dict[str, Any]:
    start_val = to_decimal(crashed_value)
    tx_rate = to_decimal(transaction_cost_pct) / Decimal("100")
    extra_gross = to_decimal(additional_investment) if decision == "invest_additional" else Decimal("0")
    sell_cost = round_inr(start_val * tx_rate) if decision == "sell_investments" else Decimal("0.00")
    buy_cost = round_inr(extra_gross * tx_rate) if decision == "invest_additional" else Decimal("0.00")
    effective_extra = extra_gross - buy_cost
    sip = Decimal("0") if decision == "sell_investments" else to_decimal(monthly_sip)
    invested_after_decision = (start_val - sell_cost) if decision == "sell_investments" else (start_val + effective_extra)

    paths_output: dict[str, Any] = {}
    chart_series: dict[str, list[float]] = {}

    for path_id, cfg in _MARKET_PATHS.items():
        annual_pct = cfg["assumed_annual_return_pct"]
        r_m = monthly_rate_from_annual_pct(annual_pct)
        points: list[dict[str, Any]] = []
        values: list[float] = []

        if decision == "sell_investments":
            locked_cash = to_float_inr(start_val - sell_cost)
            for m in range(1, horizon_months + 1):
                points.append({"month": m, "portfolio_value": locked_cash})
                values.append(locked_cash)
            ending_val = locked_cash
        else:
            bal = invested_after_decision
            for m in range(1, horizon_months + 1):
                bal = round_inr(bal * (Decimal("1") + r_m) + sip)
                val = to_float_inr(bal)
                points.append({"month": m, "portfolio_value": val})
                values.append(val)
            ending_val = to_float_inr(bal)

        paths_output[path_id] = {
            "label": cfg["label"],
            "description": cfg["description"],
            "assumed_annual_return_pct": annual_pct,
            "ending_value": ending_val,
            "net_change_from_decision_point": to_float_inr(to_decimal(ending_val) - invested_after_decision),
            "monthly_points": points,
        }
        chart_series[path_id] = values

    return {
        "paths": paths_output,
        "transaction_costs_inr": to_float_inr(sell_cost + buy_cost),
        "chart_data": {
            "labels": [f"Month {m}" for m in range(1, horizon_months + 1)],
            "series": chart_series,
        },
    }


def _decision_options() -> list[dict[str, Any]]:
    return [
        {"decision_id": "sell_investments", "label": "Sell the virtual investment", "description": "Lock in current value as cash (minus any assumed exit cost)."},
        {"decision_id": "continue_holding", "label": "Continue holding", "description": "Stay invested without adding extra money."},
        {"decision_id": "invest_additional", "label": "Make an additional virtual contribution", "description": "Deploy extra virtual cash (only appropriate if emergency reserves exist)."},
        {"decision_id": "review_liquidity_requirements", "label": "Review liquidity requirements", "description": "Check upcoming cash needs before deciding whether to hold or adjust."},
        {"decision_id": "review_needs_and_risk", "label": "Review financial risk tolerance", "description": "Pause and verify emergency reserves, goal horizon, and comfort with volatility."},
    ]


def _build_panic_components(
    *,
    request: PanicSimulateRequest,
    loss: dict[str, float],
    recovery: dict[str, float],
    realised_loss: float,
    unrealised_loss: float,
    chart_data: dict[str, Any],
    comparison_rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    return validate_safe_components([
        {"type": "virtual_investment_input", "value": request.portfolio_initial_value, "currency": "INR"},
        {"type": "market_crash_slider", "options": [10, 20, 30, 40, 50], "value": request.crash_percentage},
        {
            "type": "portfolio_value_card",
            "initial_value": loss["initial_value"],
            "current_value": loss["crashed_value"],
            "required_recovery_pct": recovery["required_gain_pct_to_recover"],
        },
        {
            "type": "profit_and_loss_card",
            "percentage_loss": loss["percentage_loss"],
            "absolute_loss": loss["loss_amount"],
            "realised_loss": realised_loss,
            "unrealised_loss": unrealised_loss,
        },
        {"type": "interactive_market_chart", "title": "Hypothetical Market Paths (Non-Guaranteed)", "chart_data": chart_data},
        {"type": "decision_buttons", "options": _decision_options()},
        {
            "type": "alternative_outcome_comparison",
            "rows": comparison_rows or [],
            "note": "Neither selling nor holding is automatically right—context such as emergency reserves and timeline matters.",
        },
    ])


def simulate_market_crash(
    request: PanicSimulateRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    loss = calculate_portfolio_loss(request.portfolio_initial_value, request.crash_percentage)
    recovery = calculate_recovery_requirement(request.crash_percentage)
    path_sim = simulate_market_paths(
        loss["crashed_value"],
        decision="continue_holding",
        monthly_sip=request.monthly_sip,
        horizon_months=request.horizon_months,
        transaction_cost_pct=request.transaction_cost_pct,
    )

    fallback = (
        f"A hypothetical {request.crash_percentage}% drop reduces INR {loss['initial_value']:,.2f} to "
        f"INR {loss['crashed_value']:,.2f} (unrealised loss of INR {loss['unrealised_loss']:,.2f}). "
        f"Recovering back to the original peak requires a +{recovery['required_gain_pct_to_recover']:.2f}% gain. "
        "Market recovery is never guaranteed—explore how different paths and decisions behave."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Explain calmly in '{request.preferred_language}' without guaranteeing recovery: {loss}, {recovery}",
        fallback_text=fallback,
        system_instruction=PANIC_SYSTEM_INSTRUCTION,
    )
    warnings = [
        STANDARD_DISCLAIMERS["no_guarantee"],
        "Market recovery is never guaranteed. A sideways market, partial recovery, or further decline is always possible.",
    ]
    if not used_live:
        warnings.append("Using deterministic explanation (live Gemini API not active).")

    components = _build_panic_components(
        request=request,
        loss=loss,
        recovery=recovery,
        realised_loss=0.0,
        unrealised_loss=loss["unrealised_loss"],
        chart_data=path_sim["chart_data"],
    )

    persisted = None
    if authenticated_user_id:
        persisted = SimulationRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "simulation_type": "investment_panic",
                "scenario_type": f"drop_{request.crash_percentage}_pct",
                "title": f"{request.crash_percentage}% Hypothetical Market Decline",
                "input_parameters": request.model_dump(),
                "simulation_results": {
                    "loss_metrics": loss,
                    "recovery_requirement": recovery,
                    "transaction_costs_inr": path_sim["transaction_costs_inr"],
                },
                "chart_data": path_sim["chart_data"],
                "ai_explanation": explanation,
                "assumptions": {"transaction_cost_pct": request.transaction_cost_pct, "paths_count": len(_MARKET_PATHS)},
                "warnings": warnings,
                "engine_version": ENGINE_VERSION,
            },
        )

    return build_response(
        feature="panic_simulator",
        input_assumptions=request.model_dump(),
        calculated_results={
            "engine_version": ENGINE_VERSION,
            "loss_metrics": loss,
            "recovery_requirement": recovery,
            "realised_loss": 0.0,
            "unrealised_loss": loss["unrealised_loss"],
            "transaction_costs_inr": path_sim["transaction_costs_inr"],
            "hypothetical_paths_if_holding": path_sim["paths"],
            "persisted_simulation": persisted,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=path_sim["chart_data"],
        components=components,
        available_actions=[
            {
                "action_id": opt["decision_id"],
                "label": opt["label"],
                "description": opt["description"],
                "target_endpoint": "/api/panic/decision",
                "payload_hint": {"decision": opt["decision_id"]},
            }
            for opt in _decision_options()
        ],
        warnings=warnings,
    )


def evaluate_panic_decision(
    request: PanicDecisionRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    loss = calculate_portfolio_loss(request.portfolio_initial_value, request.crash_percentage)
    recovery = calculate_recovery_requirement(request.crash_percentage)
    path_sim = simulate_market_paths(
        loss["crashed_value"],
        decision=request.decision,
        additional_investment=request.additional_investment,
        monthly_sip=request.monthly_sip,
        horizon_months=request.horizon_months,
        transaction_cost_pct=request.transaction_cost_pct,
    )

    tx_cost = path_sim["transaction_costs_inr"]
    realised_loss = round(loss["loss_amount"] + tx_cost, 2) if request.decision == "sell_investments" else 0.0
    unrealised_loss = 0.0 if request.decision == "sell_investments" else loss["loss_amount"]

    warnings = [
        STANDARD_DISCLAIMERS["no_guarantee"],
        "Outcomes below are illustrative paths, NOT predictions. Recovery is never guaranteed.",
    ]
    behavioral_notes: list[str] = []

    if request.decision == "sell_investments":
        behavioral_notes.append(
            f"Selling converts an unrealised drop into a permanent realised loss of INR {realised_loss:,.2f} (including INR {tx_cost:,.2f} assumed transaction cost)."
        )
        behavioral_notes.append(
            "Depending on your real liquidity needs or sleep-at-night comfort, reducing risk can sometimes be reasonable—avoid reacting purely to panic."
        )
    elif request.decision == "invest_additional":
        if request.emergency_fund_months < 3:
            warnings.append(
                "Caution: Adding extra money during a crash with less than 3 months of emergency cash increases financial fragility."
            )
            behavioral_notes.append("Prioritise rebuilding liquid emergency reserves before committing additional funds.")
        else:
            behavioral_notes.append(
                "Adding capital during declines lowers average entry cost only if the money isn't needed soon—further declines remain possible."
            )
    elif request.decision == "continue_holding":
        behavioral_notes.append(
            "Holding keeps exposure intact without locking in losses, while accepting continued volatility and possible further declines."
        )
    elif request.decision == "review_liquidity_requirements":
        behavioral_notes.append(
            "Checking upcoming bills, EMIs, and emergency reserves ensures volatile market assets are not needed for near-term obligations."
        )
    else:
        behavioral_notes.append(
            "Reviewing cash needs, emergency reserves, and risk tolerance is a calm way to align investments with personal circumstances."
        )

    fallback = (
        f"Decision '{request.decision}': realised loss INR {realised_loss:,.2f}, "
        f"unrealised loss INR {unrealised_loss:,.2f}. " + " ".join(behavioral_notes)
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Give balanced, non-judgmental feedback in '{request.preferred_language}' on decision '{request.decision}' "
        f"after a {request.crash_percentage}% drop. Realised loss: INR {realised_loss}, unrealised: INR {unrealised_loss}. "
        "Do NOT label selling or holding as automatically right. Never promise recovery.",
        fallback_text=fallback,
        system_instruction=PANIC_SYSTEM_INSTRUCTION,
    )

    components = _build_panic_components(
        request=request,
        loss=loss,
        recovery=recovery,
        realised_loss=realised_loss,
        unrealised_loss=unrealised_loss,
        chart_data=path_sim["chart_data"],
    )

    persisted = None
    if authenticated_user_id:
        persisted = SimulationRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "simulation_type": "investment_panic",
                "scenario_type": f"drop_{request.crash_percentage}_pct_{request.decision}",
                "title": f"Panic Decision: {request.decision} (-{request.crash_percentage}%)",
                "input_parameters": request.model_dump(),
                "user_decision": request.decision,
                "simulation_results": {
                    "realised_loss": realised_loss,
                    "unrealised_loss": unrealised_loss,
                    "transaction_costs_inr": tx_cost,
                    "recovery_requirement": recovery,
                },
                "chart_data": path_sim["chart_data"],
                "ai_explanation": explanation,
                "warnings": warnings,
                "engine_version": ENGINE_VERSION,
            },
        )

    return build_response(
        feature="panic_simulator",
        input_assumptions=request.model_dump(),
        calculated_results={
            "engine_version": ENGINE_VERSION,
            "decision": request.decision,
            "portfolio_value_at_decision": loss["crashed_value"],
            "percentage_loss": loss["percentage_loss"],
            "realised_loss": realised_loss,
            "unrealised_loss": unrealised_loss,
            "transaction_costs_inr": tx_cost,
            "recovery_requirement": recovery,
            "behavioral_notes": behavioral_notes,
            "market_path_outcomes": path_sim["paths"],
            "persisted_simulation": persisted,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=path_sim["chart_data"],
        components=components,
        warnings=warnings,
    )


def compare_investment_decisions(
    request: PanicCompareRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    loss = calculate_portfolio_loss(request.portfolio_initial_value, request.crash_percentage)
    recovery = calculate_recovery_requirement(request.crash_percentage)
    rows: list[dict[str, Any]] = []
    chart_data: dict[str, Any] = {}

    for dec_id in ("sell_investments", "continue_holding", "invest_additional"):
        sim = simulate_market_paths(
            loss["crashed_value"],
            decision=dec_id,
            additional_investment=request.additional_investment if dec_id == "invest_additional" else 0,
            monthly_sip=request.monthly_sip,
            horizon_months=request.horizon_months,
            transaction_cost_pct=request.transaction_cost_pct,
        )
        if dec_id == "continue_holding":
            chart_data = sim["chart_data"]
        rows.append({
            "decision": dec_id,
            "transaction_costs_inr": sim["transaction_costs_inr"],
            "realised_loss": round(loss["loss_amount"] + sim["transaction_costs_inr"], 2) if dec_id == "sell_investments" else 0.0,
            "ending_values_by_path": {pid: pdata["ending_value"] for pid, pdata in sim["paths"].items()},
        })

    fallback = (
        f"Compared selling, holding, and adding INR {request.additional_investment:,.2f} after a "
        f"{request.crash_percentage}% drop across {len(_MARKET_PATHS)} hypothetical market paths. "
        "Each option involves different trade-offs depending on liquidity, timeline, and risk comfort."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Explain neutrally in '{request.preferred_language}' without declaring a single winner: {rows}",
        fallback_text=fallback,
        system_instruction=PANIC_SYSTEM_INSTRUCTION,
    )
    components = _build_panic_components(
        request=request,
        loss=loss,
        recovery=recovery,
        realised_loss=0.0,
        unrealised_loss=loss["unrealised_loss"],
        chart_data=chart_data,
        comparison_rows=rows,
    )
    return build_response(
        feature="panic_simulator",
        input_assumptions=request.model_dump(),
        calculated_results={
            "engine_version": ENGINE_VERSION,
            "loss_metrics": loss,
            "recovery_requirement": recovery,
            "comparisons": rows,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=chart_data,
        components=components,
        warnings=[STANDARD_DISCLAIMERS["no_guarantee"]],
    )


def get_panic_history(user_id: str, *, limit: int = 20) -> FeatureResponse:
    rows = SimulationRepository().list_for_user(user_id, simulation_type="investment_panic", limit=limit)
    return build_response(
        feature="panic_simulator",
        input_assumptions={"limit": limit},
        calculated_results={"history": rows, "total_records": len(rows)},
        educational_explanation=f"Retrieved {len(rows)} saved investment panic simulation(s).",
    )
