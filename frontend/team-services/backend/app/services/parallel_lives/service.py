"""Feature 6 — Parallel Financial Lives Simulator (Cash vs FD vs Gold vs Mutual Funds)."""

from decimal import Decimal
from typing import Any
import numpy as np
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.financial_calculations import (
    apply_fee_and_hypothetical_tax,
    deflate_to_present,
    monthly_rate_from_annual_pct,
    round_inr,
    to_decimal,
    to_float_inr,
)
from app.core.safety_rules import STANDARD_DISCLAIMERS
from app.database.repositories import SimulationRepository
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.parallel import ParallelLivesRequest, ParallelScenariosRequest

ENGINE_VERSION = "2.0.0"

PARALLEL_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's educator for Parallel Financial Lives (Cash vs FD vs Gold vs Mutual Funds). "
    "Strict rules: 1) Explain why outcomes differ using risk, return, liquidity, inflation, and duration. "
    "2) NEVER pressure users to abandon FD or gold. "
    "3) NEVER describe hypothetical return assumptions as current market rates or guaranteed returns. "
    "4) NEVER force mutual funds to look superior."
)

LIQUIDITY_PROFILES = {
    "cash": "Instant liquidity; lowest volatility; high inflation erosion risk.",
    "fd": "Moderate liquidity; possible premature withdrawal penalty; predictable interest.",
    "gold": "Moderate-to-high liquidity (digital/ETF) or lower (jewellery with making charges); price fluctuates.",
    "mutual_fund": "Typically T+1 to T+3 settlement; liquid to sell, but selling during downturns can lock in losses.",
}

RISK_PROFILES = {
    "cash": "Low nominal risk; high long-term inflation risk.",
    "fd": "Low market volatility; subject to bank deposit insurance limits, tax drag, and inflation risk.",
    "gold": "Moderate-to-high price volatility; no regular interest/dividend income.",
    "mutual_fund": "Category-dependent; equity funds carry high short-term volatility and non-guaranteed returns.",
}


def calculate_real_value(
    nominal_amount: float | Decimal,
    inflation_rate_pct: float | Decimal,
    years: float | Decimal,
) -> float:
    """Convert nominal rupee value into today's purchasing power using deterministic Decimal math."""
    return to_float_inr(deflate_to_present(nominal_amount, inflation_rate_pct, years))


def _simulate_strategy_series(
    *,
    strategy_id: str,
    initial_savings: float | Decimal,
    monthly_contribution: float | Decimal,
    duration_years: int,
    annual_return_pct: float,
    inflation_rate_pct: float,
    annual_fee_pct: float,
    hypothetical_tax_rate_pct: float,
) -> dict[str, Any]:
    gross_r_m = monthly_rate_from_annual_pct(annual_return_pct)
    net_annual_rate = annual_return_pct - annual_fee_pct
    r_m = monthly_rate_from_annual_pct(net_annual_rate)

    bal = to_decimal(initial_savings)
    gross_bal = to_decimal(initial_savings)
    contributed = to_decimal(initial_savings)
    monthly_pmt = to_decimal(monthly_contribution)

    yearly_nominal: list[float] = []
    yearly_real: list[float] = []
    yearly_contributed: list[float] = []
    monthly_nominal: list[float] = []

    for year in range(1, duration_years + 1):
        for _ in range(12):
            gross_bal = gross_bal * (Decimal("1") + gross_r_m) + monthly_pmt
            bal = bal * (Decimal("1") + r_m) + monthly_pmt
            contributed += monthly_pmt
            monthly_nominal.append(to_float_inr(bal))
        nominal_y = round_inr(bal)
        real_y = deflate_to_present(nominal_y, inflation_rate_pct, year)
        yearly_nominal.append(to_float_inr(nominal_y))
        yearly_real.append(to_float_inr(real_y))
        yearly_contributed.append(to_float_inr(contributed))

    nominal_final = round_inr(bal)
    fees_estimate = round_inr(max(Decimal("0.00"), gross_bal - bal))
    tax_amt, post_tax_final, net_gain = apply_fee_and_hypothetical_tax(
        contributed, nominal_final, hypothetical_tax_rate_pct
    )
    inflation_adjusted_final = deflate_to_present(post_tax_final, inflation_rate_pct, duration_years)

    return {
        "strategy": strategy_id,
        "assumed_gross_return_pct": annual_return_pct,
        "annual_fee_pct": annual_fee_pct,
        "estimated_fees_paid": to_float_inr(fees_estimate),
        "assumed_net_return_pct": round(net_annual_rate, 2),
        "hypothetical_tax_rate_pct": hypothetical_tax_rate_pct,
        "total_contributions": to_float_inr(contributed),
        "nominal_final_value": to_float_inr(nominal_final),
        "hypothetical_tax_amount": to_float_inr(tax_amt),
        "post_tax_nominal_final_value": to_float_inr(post_tax_final),
        "inflation_adjusted_final_value": to_float_inr(inflation_adjusted_final),
        "hypothetical_net_growth": to_float_inr(net_gain),
        "liquidity_characteristics": LIQUIDITY_PROFILES[strategy_id],
        "risk_characteristics": RISK_PROFILES[strategy_id],
        "is_guaranteed": False,
        "assumptions_label": "Hypothetical editable assumption (NOT a current market rate or guarantee).",
        "yearly_series": {
            "nominal": yearly_nominal,
            "inflation_adjusted": yearly_real,
            "contributions": yearly_contributed,
        },
        "monthly_series": monthly_nominal,
    }


def simulate_cash_savings(
    initial_savings: float,
    monthly_contribution: float,
    duration_years: int,
    return_pct: float = 3.0,
    inflation_pct: float = 6.0,
    fee_pct: float = 0.0,
    tax_pct: float = 0.0,
) -> dict[str, Any]:
    return _simulate_strategy_series(
        strategy_id="cash",
        initial_savings=initial_savings,
        monthly_contribution=monthly_contribution,
        duration_years=duration_years,
        annual_return_pct=return_pct,
        inflation_rate_pct=inflation_pct,
        annual_fee_pct=fee_pct,
        hypothetical_tax_rate_pct=tax_pct,
    )


def simulate_fd_growth(
    initial_savings: float,
    monthly_contribution: float,
    duration_years: int,
    return_pct: float = 6.8,
    inflation_pct: float = 6.0,
    fee_pct: float = 0.0,
    tax_pct: float = 10.0,
) -> dict[str, Any]:
    return _simulate_strategy_series(
        strategy_id="fd",
        initial_savings=initial_savings,
        monthly_contribution=monthly_contribution,
        duration_years=duration_years,
        annual_return_pct=return_pct,
        inflation_rate_pct=inflation_pct,
        annual_fee_pct=fee_pct,
        hypothetical_tax_rate_pct=tax_pct,
    )


def simulate_gold_growth(
    initial_savings: float,
    monthly_contribution: float,
    duration_years: int,
    returns_by_scenario: dict[str, float] | None = None,
    inflation_pct: float = 6.0,
    fee_pct: float = 0.5,
    tax_pct: float = 12.5,
) -> dict[str, Any]:
    rates = returns_by_scenario or {"positive": 11.0, "neutral": 8.0, "negative": 2.0}
    scenarios = {
        name: _simulate_strategy_series(
            strategy_id="gold",
            initial_savings=initial_savings,
            monthly_contribution=monthly_contribution,
            duration_years=duration_years,
            annual_return_pct=rate,
            inflation_rate_pct=inflation_pct,
            annual_fee_pct=fee_pct,
            hypothetical_tax_rate_pct=tax_pct,
        )
        for name, rate in rates.items()
    }
    return {
        "strategy": "gold",
        "is_guaranteed": False,
        "liquidity_characteristics": LIQUIDITY_PROFILES["gold"],
        "risk_characteristics": RISK_PROFILES["gold"],
        "scenarios": scenarios,
        "primary_neutral": scenarios["neutral"],
        "downside_scenario": scenarios["negative"],
    }


def simulate_mutual_fund_growth(
    initial_savings: float,
    monthly_contribution: float,
    duration_years: int,
    returns_by_scenario: dict[str, float] | None = None,
    inflation_pct: float = 6.0,
    fee_pct: float = 1.0,
    tax_pct: float = 12.5,
) -> dict[str, Any]:
    rates = returns_by_scenario or {"positive": 14.0, "neutral": 10.5, "negative": -2.0}
    scenarios = {
        name: _simulate_strategy_series(
            strategy_id="mutual_fund",
            initial_savings=initial_savings,
            monthly_contribution=monthly_contribution,
            duration_years=duration_years,
            annual_return_pct=rate,
            inflation_rate_pct=inflation_pct,
            annual_fee_pct=fee_pct,
            hypothetical_tax_rate_pct=tax_pct,
        )
        for name, rate in rates.items()
    }
    return {
        "strategy": "mutual_fund",
        "is_guaranteed": False,
        "liquidity_characteristics": LIQUIDITY_PROFILES["mutual_fund"],
        "risk_characteristics": RISK_PROFILES["mutual_fund"],
        "scenarios": scenarios,
        "primary_neutral": scenarios["neutral"],
        "downside_scenario": scenarios["negative"],
    }


def _run_seeded_monte_carlo(
    initial_savings: float,
    monthly_contribution: float,
    duration_years: int,
    *,
    annual_mean_pct: float,
    annual_vol_pct: float,
    runs: int,
    seed: int,
) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    months = duration_years * 12
    mu_m = (annual_mean_pct / 100.0) / 12.0
    sigma_m = (annual_vol_pct / 100.0) / np.sqrt(12.0)
    shocks = rng.normal(loc=mu_m, scale=sigma_m, size=(runs, months))
    bal = np.full(runs, float(initial_savings), dtype=float)
    for m in range(months):
        bal = np.maximum(0.0, bal * (1.0 + shocks[:, m]) + float(monthly_contribution))
    return {
        "runs": runs,
        "seed": seed,
        "assumed_annual_mean_pct": annual_mean_pct,
        "assumed_annual_volatility_pct": annual_vol_pct,
        "p10_value": round(float(np.percentile(bal, 10)), 2),
        "p50_median_value": round(float(np.percentile(bal, 50)), 2),
        "p90_value": round(float(np.percentile(bal, 90)), 2),
        "disclaimer": "Illustrative normal-distribution simulation; real market returns exhibit fat tails and are not guaranteed.",
    }


def _build_parallel_components(
    request: ParallelLivesRequest,
    cash: dict[str, Any],
    fd: dict[str, Any],
    gold: dict[str, Any],
    mf: dict[str, Any],
    chart_data: dict[str, Any],
) -> list[dict[str, Any]]:
    real_chart = {
        "labels": chart_data["labels"],
        "series": {
            "cash_real": cash["yearly_series"]["inflation_adjusted"],
            "fd_real": fd["yearly_series"]["inflation_adjusted"],
            "gold_neutral_real": gold["scenarios"]["neutral"]["yearly_series"]["inflation_adjusted"],
            "mutual_fund_neutral_real": mf["scenarios"]["neutral"]["yearly_series"]["inflation_adjusted"],
        },
    }
    return validate_safe_components([
        {"type": "initial_savings_input", "value": request.initial_savings},
        {"type": "monthly_contribution_input", "value": request.monthly_contribution},
        {"type": "duration_slider", "min": 1, "max": 40, "value": request.duration_years},
        {
            "type": "return_assumption_controls",
            "editable": True,
            "label": "Hypothetical Assumptions (Not Guaranteed)",
            "cash_return_pct": request.cash_return_pct,
            "fd_return_pct": request.fd_return_pct,
            "inflation_rate_pct": request.inflation_rate_pct,
            "gold_returns": request.gold_returns.model_dump(),
            "mutual_fund_returns": request.mutual_fund_returns.model_dump(),
        },
        {"type": "four_line_growth_chart", "title": "Four Parallel Financial Lives (Nominal INR)", "chart_data": chart_data},
        {
            "type": "investment_comparison_table",
            "rows": [
                {"life": "Life A: Cash", "nominal": cash["nominal_final_value"], "real": cash["inflation_adjusted_final_value"], "fees": cash["estimated_fees_paid"]},
                {"life": "Life B: FD", "nominal": fd["nominal_final_value"], "real": fd["inflation_adjusted_final_value"], "fees": fd["estimated_fees_paid"]},
                {"life": "Life C: Gold (Neutral)", "nominal": gold["primary_neutral"]["nominal_final_value"], "real": gold["primary_neutral"]["inflation_adjusted_final_value"], "fees": gold["primary_neutral"]["estimated_fees_paid"]},
                {"life": "Life D: Mutual Fund (Neutral)", "nominal": mf["primary_neutral"]["nominal_final_value"], "real": mf["primary_neutral"]["inflation_adjusted_final_value"], "fees": mf["primary_neutral"]["estimated_fees_paid"]},
            ],
        },
        {"type": "inflation_adjusted_value_chart", "title": "Inflation-Adjusted Real Value (Today's INR)", "chart_data": real_chart},
        {
            "type": "risk_and_liquidity_cards",
            "cards": [
                {"life": "Cash", "liquidity": LIQUIDITY_PROFILES["cash"], "risk": RISK_PROFILES["cash"]},
                {"life": "FD", "liquidity": LIQUIDITY_PROFILES["fd"], "risk": RISK_PROFILES["fd"]},
                {"life": "Gold", "liquidity": LIQUIDITY_PROFILES["gold"], "risk": RISK_PROFILES["gold"]},
                {"life": "Mutual Funds", "liquidity": LIQUIDITY_PROFILES["mutual_fund"], "risk": RISK_PROFILES["mutual_fund"]},
            ],
        },
    ])


def compare_parallel_lives(
    request: ParallelLivesRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    cash = simulate_cash_savings(
        request.initial_savings, request.monthly_contribution, request.duration_years,
        return_pct=request.cash_return_pct, inflation_pct=request.inflation_rate_pct,
        fee_pct=request.fees_pct.get("cash", 0.0), tax_pct=request.hypothetical_tax_rate_pct.get("cash", 0.0),
    )
    fd = simulate_fd_growth(
        request.initial_savings, request.monthly_contribution, request.duration_years,
        return_pct=request.fd_return_pct, inflation_pct=request.inflation_rate_pct,
        fee_pct=request.fees_pct.get("fd", 0.0), tax_pct=request.hypothetical_tax_rate_pct.get("fd", 10.0),
    )
    gold = simulate_gold_growth(
        request.initial_savings, request.monthly_contribution, request.duration_years,
        returns_by_scenario=request.gold_returns.model_dump(), inflation_pct=request.inflation_rate_pct,
        fee_pct=request.fees_pct.get("gold", 0.5), tax_pct=request.hypothetical_tax_rate_pct.get("gold", 12.5),
    )
    mf = simulate_mutual_fund_growth(
        request.initial_savings, request.monthly_contribution, request.duration_years,
        returns_by_scenario=request.mutual_fund_returns.model_dump(), inflation_pct=request.inflation_rate_pct,
        fee_pct=request.fees_pct.get("mutual_fund", 1.0), tax_pct=request.hypothetical_tax_rate_pct.get("mutual_fund", 12.5),
    )

    chart_data = {
        "labels": [f"Year {y}" for y in range(1, request.duration_years + 1)],
        "series": {
            "total_contributions": cash["yearly_series"]["contributions"],
            "cash_nominal": cash["yearly_series"]["nominal"],
            "cash_real": cash["yearly_series"]["inflation_adjusted"],
            "fd_nominal": fd["yearly_series"]["nominal"],
            "fd_real": fd["yearly_series"]["inflation_adjusted"],
            "gold_neutral_nominal": gold["scenarios"]["neutral"]["yearly_series"]["nominal"],
            "gold_negative_nominal": gold["scenarios"]["negative"]["yearly_series"]["nominal"],
            "gold_positive_nominal": gold["scenarios"]["positive"]["yearly_series"]["nominal"],
            "mutual_fund_neutral_nominal": mf["scenarios"]["neutral"]["yearly_series"]["nominal"],
            "mutual_fund_negative_nominal": mf["scenarios"]["negative"]["yearly_series"]["nominal"],
            "mutual_fund_positive_nominal": mf["scenarios"]["positive"]["yearly_series"]["nominal"],
        },
    }

    fallback = (
        f"Over {request.duration_years} years with INR {cash['total_contributions']:,.2f} contributed "
        f"(assuming {request.inflation_rate_pct}% inflation): "
        f"Cash real value is INR {cash['inflation_adjusted_final_value']:,.2f}, "
        f"FD real value is INR {fd['inflation_adjusted_final_value']:,.2f}, "
        f"Gold neutral/downside nominal values are INR {gold['primary_neutral']['nominal_final_value']:,.2f} / "
        f"INR {gold['downside_scenario']['nominal_final_value']:,.2f}, and Mutual Fund neutral/downside "
        f"nominal values are INR {mf['primary_neutral']['nominal_final_value']:,.2f} / "
        f"INR {mf['downside_scenario']['nominal_final_value']:,.2f}. "
        "Neither gold nor mutual funds are guaranteed-return products."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Explain in '{request.preferred_language}' without changing numbers, pressuring users to drop FD/gold, or promising returns:\n{fallback}",
        fallback_text=fallback,
        system_instruction=PARALLEL_SYSTEM_INSTRUCTION,
    )

    warnings = [
        STANDARD_DISCLAIMERS["no_guarantee"],
        "All return, tax, and fee values are editable hypothetical assumptions—NOT current market rates or guarantees.",
    ]
    if not used_live:
        warnings.append("Using deterministic summary explanation (live Gemini API not active).")

    components = _build_parallel_components(request, cash, fd, gold, mf, chart_data)
    persisted = None
    if authenticated_user_id:
        persisted = SimulationRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "simulation_type": "parallel_financial_lives",
                "scenario_type": f"comparison_{request.duration_years}y",
                "title": f"{request.duration_years}-Year Parallel Lives Comparison",
                "input_parameters": request.model_dump(),
                "simulation_results": {
                    "cash_real": cash["inflation_adjusted_final_value"],
                    "fd_real": fd["inflation_adjusted_final_value"],
                    "gold_neutral_nominal": gold["primary_neutral"]["nominal_final_value"],
                    "mutual_fund_neutral_nominal": mf["primary_neutral"]["nominal_final_value"],
                },
                "chart_data": chart_data,
                "ai_explanation": explanation,
                "assumptions": {"inflation_rate_pct": request.inflation_rate_pct, "editable": True},
                "warnings": warnings,
                "engine_version": ENGINE_VERSION,
            },
        )

    return build_response(
        feature="parallel_lives",
        input_assumptions=request.model_dump(),
        calculated_results={
            "engine_version": ENGINE_VERSION,
            "cash_savings": cash,
            "fixed_deposit": fd,
            "gold": gold,
            "mutual_funds": mf,
            "persisted_simulation": persisted,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=chart_data,
        components=components,
        warnings=warnings,
    )


def simulate_return_scenarios(
    request: ParallelScenariosRequest,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    base_resp = compare_parallel_lives(
        request,
        authenticated_user_id=authenticated_user_id,
        gemini_client=gemini_client,
    )
    monte_carlo = None
    if request.run_monte_carlo:
        monte_carlo = {
            "gold": _run_seeded_monte_carlo(
                request.initial_savings, request.monthly_contribution, request.duration_years,
                annual_mean_pct=request.gold_returns.neutral - request.fees_pct.get("gold", 0.5),
                annual_vol_pct=14.0, runs=request.monte_carlo_runs, seed=request.monte_carlo_seed,
            ),
            "mutual_fund": _run_seeded_monte_carlo(
                request.initial_savings, request.monthly_contribution, request.duration_years,
                annual_mean_pct=request.mutual_fund_returns.neutral - request.fees_pct.get("mutual_fund", 1.0),
                annual_vol_pct=18.0, runs=request.monte_carlo_runs, seed=request.monte_carlo_seed + 1,
            ),
        }
    base_resp.calculated_results["monte_carlo"] = monte_carlo
    base_resp.data = base_resp.calculated_results
    return base_resp


def get_parallel_history(user_id: str, *, limit: int = 20) -> FeatureResponse:
    rows = SimulationRepository().list_for_user(user_id, simulation_type="parallel_financial_lives", limit=limit)
    return build_response(
        feature="parallel_lives",
        input_assumptions={"limit": limit},
        calculated_results={"history": rows, "total_records": len(rows)},
        educational_explanation=f"Retrieved {len(rows)} saved parallel financial lives simulation(s).",
    )
