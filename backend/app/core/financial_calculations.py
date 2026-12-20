"""Deterministic financial calculation engine using Decimal and paise precision.

Gemini MUST NEVER independently calculate financial outputs; all feature modules
call the pure, deterministic functions defined here.
"""

from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from app.core.exceptions import InvalidInputError

TWO_DP = Decimal("0.01")
FOUR_DP = Decimal("0.0001")
PAISE_PER_INR = Decimal("100")


def to_decimal(value: Decimal | int | float | str) -> Decimal:
    """Safely convert a numeric input into a Decimal."""
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise InvalidInputError(f"Invalid numeric value: {value!r}") from exc


def round_inr(value: Decimal | int | float | str) -> Decimal:
    """Round an INR monetary value to 2 decimal places (paise precision)."""
    return to_decimal(value).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def to_float_inr(value: Decimal | int | float | str) -> float:
    """Convert an INR value rounded to 2 decimal places into a JSON-serializable float."""
    return float(round_inr(value))


def inr_to_paise(amount_inr: Decimal | int | float | str) -> int:
    """Convert INR amount to exact integer paise."""
    return int((to_decimal(amount_inr) * PAISE_PER_INR).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def paise_to_inr(paise: int) -> Decimal:
    """Convert integer paise back to Decimal INR."""
    return (Decimal(paise) / PAISE_PER_INR).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def monthly_rate_from_annual_pct(annual_rate_pct: Decimal | int | float | str) -> Decimal:
    """Compute effective monthly compounding rate from nominal annual percentage."""
    annual = to_decimal(annual_rate_pct) / Decimal("100")
    if annual <= Decimal("-1"):
        raise InvalidInputError("Annual rate cannot be less than or equal to -100%.")
    # Effective monthly rate: (1 + r_annual)^(1/12) - 1
    monthly_factor = float(Decimal("1") + annual) ** (1.0 / 12.0)
    return Decimal(str(monthly_factor)) - Decimal("1")


def future_value_lumpsum(
    principal: Decimal | int | float,
    annual_rate_pct: Decimal | int | float,
    months: int,
) -> Decimal:
    """Future value of a lump sum compounded monthly."""
    if months < 0:
        raise InvalidInputError("months cannot be negative.")
    p = to_decimal(principal)
    if p < 0:
        raise InvalidInputError("principal cannot be negative.")
    if months == 0:
        return round_inr(p)
    r_m = monthly_rate_from_annual_pct(annual_rate_pct)
    if r_m == 0:
        return round_inr(p)
    fv = p * ((Decimal("1") + r_m) ** months)
    return round_inr(fv)


def future_value_sip(
    monthly_contribution: Decimal | int | float,
    annual_rate_pct: Decimal | int | float,
    months: int,
) -> Decimal:
    """Future value of a recurring end-of-month contribution (SIP)."""
    if months < 0:
        raise InvalidInputError("months cannot be negative.")
    pmt = to_decimal(monthly_contribution)
    if pmt < 0:
        raise InvalidInputError("monthly_contribution cannot be negative.")
    if months == 0 or pmt == 0:
        return Decimal("0.00")
    r_m = monthly_rate_from_annual_pct(annual_rate_pct)
    if r_m == 0:
        return round_inr(pmt * Decimal(months))
    growth = (Decimal("1") + r_m) ** months
    fv = pmt * ((growth - Decimal("1")) / r_m)
    return round_inr(fv)


def adjust_for_inflation(
    amount: Decimal | int | float,
    annual_inflation_pct: Decimal | int | float,
    years: Decimal | int | float,
) -> Decimal:
    """Compute future nominal cost adjusted for compound inflation."""
    amt = to_decimal(amount)
    infl = to_decimal(annual_inflation_pct) / Decimal("100")
    yrs = to_decimal(years)
    if amt < 0 or yrs < 0:
        raise InvalidInputError("amount and years must be non-negative.")
    factor = Decimal(str(float(Decimal("1") + infl) ** float(yrs)))
    return round_inr(amt * factor)


def deflate_to_present(
    nominal_amount: Decimal | int | float,
    annual_inflation_pct: Decimal | int | float,
    years: Decimal | int | float,
) -> Decimal:
    """Convert a future nominal rupee value back into today's purchasing power."""
    amt = to_decimal(nominal_amount)
    infl = to_decimal(annual_inflation_pct) / Decimal("100")
    yrs = to_decimal(years)
    if infl <= Decimal("-1") or yrs < 0:
        raise InvalidInputError("Invalid inflation rate or years.")
    if yrs == 0 or infl == 0:
        return round_inr(amt)
    factor = Decimal(str(float(Decimal("1") + infl) ** float(yrs)))
    return round_inr(amt / factor)


def required_monthly_sip(
    target_amount: Decimal | int | float,
    existing_savings: Decimal | int | float,
    annual_return_pct: Decimal | int | float,
    months: int,
) -> Decimal:
    """Calculate monthly contribution needed to reach target_amount after existing_savings grows."""
    if months <= 0:
        raise InvalidInputError("months must be greater than zero.")
    target = to_decimal(target_amount)
    existing = to_decimal(existing_savings)
    if target < 0 or existing < 0:
        raise InvalidInputError("target_amount and existing_savings must be non-negative.")

    existing_fv = future_value_lumpsum(existing, annual_return_pct, months)
    remaining = target - existing_fv
    if remaining <= 0:
        return Decimal("0.00")

    r_m = monthly_rate_from_annual_pct(annual_return_pct)
    if r_m == 0:
        return round_inr(remaining / Decimal(months))
    growth = (Decimal("1") + r_m) ** months
    pmt = remaining * r_m / (growth - Decimal("1"))
    return round_inr(pmt)


def estimate_months_to_goal(
    target_amount: Decimal | int | float,
    existing_savings: Decimal | int | float,
    monthly_contribution: Decimal | int | float,
    annual_return_pct: Decimal | int | float,
    max_months: int = 600,
) -> int | None:
    """Simulate month-by-month to find how many months are needed to reach target_amount.

    Returns None if target is unreachable within max_months.
    """
    target = to_decimal(target_amount)
    balance = to_decimal(existing_savings)
    pmt = to_decimal(monthly_contribution)
    if balance >= target:
        return 0
    if pmt <= 0 and to_decimal(annual_return_pct) <= 0:
        return None
    r_m = monthly_rate_from_annual_pct(annual_return_pct)
    for month in range(1, max_months + 1):
        balance = balance * (Decimal("1") + r_m) + pmt
        if balance >= target:
            return month
    return None


def calculate_loss_amount_and_pct(
    initial_value: Decimal | int | float,
    current_value: Decimal | int | float,
) -> tuple[Decimal, Decimal]:
    """Return (loss_amount, loss_percentage). Loss is positive when current < initial."""
    initial = to_decimal(initial_value)
    current = to_decimal(current_value)
    if initial <= 0:
        raise InvalidInputError("initial_value must be greater than zero.")
    loss_amt = round_inr(initial - current)
    loss_pct = ((initial - current) / initial * Decimal("100")).quantize(TWO_DP, rounding=ROUND_HALF_UP)
    return loss_amt, loss_pct


def recovery_gain_required_pct(drop_pct: Decimal | int | float) -> Decimal:
    """Compute percentage gain needed to recover from a given percentage drop."""
    d = to_decimal(drop_pct)
    if d < 0 or d >= Decimal("100"):
        raise InvalidInputError("drop_pct must be between 0 (inclusive) and 100 (exclusive).")
    if d == 0:
        return Decimal("0.00")
    remaining = Decimal("100") - d
    required = (d / remaining) * Decimal("100")
    return required.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def apply_fee_and_hypothetical_tax(
    principal: Decimal | int | float,
    gross_final_value: Decimal | int | float,
    tax_rate_pct: Decimal | int | float,
) -> tuple[Decimal, Decimal, Decimal]:
    """Apply hypothetical tax on positive gains only.

    Returns (hypothetical_tax, net_final_value, net_gain).
    """
    p = to_decimal(principal)
    gross = to_decimal(gross_final_value)
    rate = to_decimal(tax_rate_pct) / Decimal("100")
    if rate < 0 or rate >= Decimal("1"):
        raise InvalidInputError("tax_rate_pct must be in [0, 100).")
    gross_gain = gross - p
    tax = round_inr(gross_gain * rate) if gross_gain > 0 else Decimal("0.00")
    net_final = round_inr(gross - tax)
    net_gain = round_inr(net_final - p)
    return tax, net_final, net_gain
