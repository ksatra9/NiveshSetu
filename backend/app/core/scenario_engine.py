"""Shared monthly cashflow scenario engine separating accessible cash from investments."""

from decimal import Decimal
from app.core.financial_calculations import (
    monthly_rate_from_annual_pct,
    round_inr,
    to_decimal,
    to_float_inr,
)


def project_monthly_cashflow(
    *,
    months: int,
    starting_cash: Decimal | int | float,
    starting_investments: Decimal | int | float,
    monthly_incomes: list[Decimal],
    monthly_essential_expenses: list[Decimal],
    monthly_discretionary_expenses: list[Decimal],
    monthly_emis: list[Decimal],
    one_time_shocks: dict[int, Decimal],
    base_monthly_sip: Decimal | int | float,
    pause_sip_when_unsafe: bool = False,
    emergency_months_mask: list[bool] | None = None,
    safety_buffer_months: int = 3,
    annual_investment_return_pct: float = 8.0,
) -> dict:
    """Run a deterministic month-by-month cashflow projection.

    Accessible cash is strictly separated from virtual investment assets so
    emergency resilience is never overstated by illiquid/volatile holdings.
    """
    cash = to_decimal(starting_cash)
    investments = to_decimal(starting_investments)
    base_sip = to_decimal(base_monthly_sip)
    r_m = monthly_rate_from_annual_pct(annual_investment_return_pct)

    timeline: list[dict] = []
    max_shortfall = Decimal("0.00")
    first_insufficient_month: int | None = None
    total_sip_contributed = Decimal("0.00")
    total_sip_paused = Decimal("0.00")
    paused_months = 0

    for idx in range(months):
        month_num = idx + 1
        income = monthly_incomes[idx]
        essential = monthly_essential_expenses[idx]
        discretionary = monthly_discretionary_expenses[idx]
        emi = monthly_emis[idx]
        shock = one_time_shocks.get(month_num, Decimal("0.00"))
        in_emergency = bool(emergency_months_mask[idx]) if emergency_months_mask else False

        obligations = essential + emi
        required_buffer = obligations * Decimal(safety_buffer_months)
        effective_sip = base_sip
        sip_paused = False

        if pause_sip_when_unsafe and base_sip > 0:
            projected_cash_before_sip = cash + income - (essential + discretionary + emi + shock)
            if in_emergency or projected_cash_before_sip < required_buffer:
                effective_sip = Decimal("0.00")
                sip_paused = True
                paused_months += 1
                total_sip_paused += base_sip

        total_outflow = essential + discretionary + emi + shock + effective_sip
        cash = round_inr(cash + income - total_outflow)
        investments = round_inr(investments * (Decimal("1") + r_m) + effective_sip)
        total_sip_contributed += effective_sip

        shortfall = round_inr(abs(cash)) if cash < 0 else Decimal("0.00")
        if cash < 0:
            if first_insufficient_month is None:
                first_insufficient_month = month_num
            if shortfall > max_shortfall:
                max_shortfall = shortfall

        timeline.append(
            {
                "month": month_num,
                "income": to_float_inr(income),
                "essential_expenses": to_float_inr(essential),
                "discretionary_expenses": to_float_inr(discretionary),
                "emi": to_float_inr(emi),
                "emergency_cost": to_float_inr(shock),
                "sip_contribution": to_float_inr(effective_sip),
                "sip_paused": sip_paused,
                "accessible_cash_balance": to_float_inr(cash),
                "virtual_investment_corpus": to_float_inr(investments),
                "shortfall": to_float_inr(shortfall),
                "in_emergency": in_emergency,
            }
        )

    # Calculate post-horizon recovery months under explicit assumption:
    # normal monthly surplus resumes using last month's income - (essential + discretionary + emi + base_sip)
    last_surplus = (
        monthly_incomes[-1]
        - (
            monthly_essential_expenses[-1]
            + monthly_discretionary_expenses[-1]
            + monthly_emis[-1]
        )
    )
    target_buffer = (monthly_essential_expenses[-1] + monthly_emis[-1]) * Decimal(safety_buffer_months)
    recovery_months: int | None
    if cash >= target_buffer:
        recovery_months = 0
    elif last_surplus <= 0:
        recovery_months = None
    else:
        gap = target_buffer - cash
        recovery_months = int((gap / last_surplus).to_integral_value(rounding="ROUND_CEILING"))

    return {
        "monthly_timeline": timeline,
        "ending_accessible_cash": to_float_inr(cash),
        "ending_virtual_investments": to_float_inr(investments),
        "max_funding_shortfall": to_float_inr(max_shortfall),
        "first_insufficient_cash_month": first_insufficient_month,
        "total_sip_contributed": to_float_inr(total_sip_contributed),
        "total_sip_paused": to_float_inr(total_sip_paused),
        "sip_paused_months": paused_months,
        "recovery_timeline_months_to_buffer": recovery_months,
        "target_safety_buffer_amount": to_float_inr(target_buffer),
        "recovery_assumption": (
            f"Assumes post-emergency net surplus of INR {to_float_inr(last_surplus):,.2f}/month "
            f"(before discretionary SIP) to rebuild a {safety_buffer_months}-month buffer."
        ),
    }
