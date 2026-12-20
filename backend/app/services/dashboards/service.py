"""Deterministic services for the 5 standalone dashboards.

STRICT GUARANTEE: None of these functions call Gemini or Sarvam AI.
All five dashboards remain 100% operational even if external AI APIs are offline.
"""

import math
from decimal import Decimal
from typing import Any
from app.core.exceptions import InvalidInputError
from app.core.financial_calculations import (
    deflate_to_present,
    monthly_rate_from_annual_pct,
    round_inr,
    to_decimal,
    to_float_inr,
)
from app.database.repositories import (
    AdaptiveSIPRepository,
    AnalyticsRepository,
    FinancialProfileRepository,
    PortfolioRepository,
    ReadinessRepository,
    SimulationRepository,
    TransactionRepository,
    VirtualWalletRepository,
)
from app.schemas.dashboards import (
    AdaptiveSIPComputeRequest,
    AdaptiveSIPPlanRequest,
    DigitalTwinRequest,
    TransactionIngestRequest,
    VirtualDepositRequest,
    VirtualInvestRequest,
)
from app.services.financial_insights.service import (
    analyse_transactions,
    detect_spending_anomalies,
)

# Clearly tagged synthetic demonstration unit prices (NOT real market quotes)
SYNTHETIC_ASSET_PRICES: dict[str, tuple[str, float]] = {
    "index_basket": ("Virtual Broad Index Basket (Synthetic)", 103.50),
    "debt_basket": ("Virtual Stable Debt Basket (Synthetic)", 101.20),
    "gold_synthetic": ("Virtual Gold Tracker (Synthetic)", 105.00),
    "fd_synthetic": ("Virtual Fixed Deposit Unit (Synthetic)", 106.80),
    "liquid_cash": ("Virtual Liquid Reserve Unit (Synthetic)", 100.00),
}


def _require_fp(user_id: str) -> dict[str, Any]:
    fp = FinancialProfileRepository().get_by_user(user_id)
    if fp is None:
        raise InvalidInputError("Save your financial profile first.")
    return fp


# 1. Financial Readiness Engine
def compute_financial_readiness(user_id: str) -> dict[str, Any]:
    fp = FinancialProfileRepository().get_by_user(user_id)
    if not fp:
        raise InvalidInputError("Save your financial profile before checking readiness.")
    income = to_decimal(fp["monthly_income"])
    essential = to_decimal(fp["monthly_essential_expenses"])
    discretionary = to_decimal(fp["monthly_discretionary_expenses"])
    emi = to_decimal(fp["monthly_emi"])
    ef = to_decimal(fp["emergency_fund"])
    if income <= 0 or min(essential, discretionary, emi, ef) < 0:
        raise InvalidInputError("Readiness requires positive income and non-negative expenses, EMI and reserves.")

    total_exp = essential + discretionary + emi
    surplus = round_inr(income - total_exp)
    obligation = essential + emi
    ef_months = float((ef / obligation).quantize(Decimal("0.01"))) if obligation > 0 else 0.0
    savings_ratio = float((surplus / income).quantize(Decimal("0.0001"))) if income > 0 else 0.0
    dti = float((emi / income).quantize(Decimal("0.0001"))) if income > 0 else 0.0

    stability_map = {"salaried": 90.0, "merchant": 65.0, "freelancer": 55.0, "irregular": 50.0, "other": 60.0}
    stability = stability_map.get(fp.get("income_type", "salaried"), 60.0)

    ef_score = min(100.0, round((ef_months / 6.0) * 100.0, 2))
    sav_score = min(100.0, max(0.0, round((savings_ratio / 0.30) * 100.0, 2)))
    dti_score = min(100.0, max(0.0, round((1.0 - min(dti, 0.5) / 0.5) * 100.0, 2)))
    overall = round((ef_score * 0.35) + (sav_score * 0.25) + (dti_score * 0.20) + (stability * 0.20), 2)

    breakdown = {
        "emergency_score": ef_score,
        "savings_score": sav_score,
        "debt_score": dti_score,
        "stability_score": stability,
    }
    repo = ReadinessRepository()
    snapshot = {
        key: fp[key] for key in (
            "monthly_income", "monthly_essential_expenses", "monthly_discretionary_expenses",
            "monthly_emi", "emergency_fund", "cash_savings", "income_type",
        )
    }
    saved = repo.get_latest(user_id)
    version = "1.1.0"
    if not saved or saved.get("financial_profile_snapshot") != snapshot or saved.get("engine_version") != version:
        saved = repo.save_snapshot(user_id, {
            "readiness_score": overall,
            "emergency_coverage_months": ef_months,
            "savings_ratio": savings_ratio,
            "debt_to_income_ratio": dti,
            "income_stability_score": stability,
            "monthly_surplus": to_float_inr(surplus),
            "score_breakdown": breakdown,
            "financial_profile_snapshot": snapshot,
            "engine_version": version,
        })
    history = repo.list_history(user_id, limit=12)
    return {"latest": saved, "history": history, "ai_dependency": False}


# 2. Financial Digital Twin (persists in public.simulations as financial_time_machine)
def run_financial_digital_twin(user_id: str, req: DigitalTwinRequest) -> dict[str, Any]:
    fp = _require_fp(user_id)
    sip = to_decimal(req.monthly_sip_override if req.monthly_sip_override is not None else fp["monthly_sip"])
    # cash_savings excludes emergency_fund -> no double counting!
    cash = to_decimal(fp["cash_savings"])
    ef = to_decimal(fp["emergency_fund"])
    investments = to_decimal(fp["fd_value"]) + to_decimal(fp["gold_value"]) + to_decimal(fp["mutual_fund_value"])
    debt = to_decimal(fp["total_debt"])
    monthly_surplus = max(
        Decimal("0.00"),
        to_decimal(fp["monthly_income"])
        - (to_decimal(fp["monthly_essential_expenses"]) + to_decimal(fp["monthly_discretionary_expenses"]) + to_decimal(fp["monthly_emi"])),
    )
    r_m = monthly_rate_from_annual_pct(req.assumed_annual_return_pct)

    labels: list[str] = []
    nom_net_worth: list[float] = []
    real_net_worth: list[float] = []
    inv_series: list[float] = []
    cash_series: list[float] = []
    debt_series: list[float] = []

    for y in range(1, req.years + 1):
        for _ in range(12):
            actual_sip = min(sip, monthly_surplus)
            leftover = monthly_surplus - actual_sip
            cash = round_inr(cash + leftover)
            investments = round_inr(investments * (Decimal("1") + r_m) + actual_sip)
            debt = round_inr(max(Decimal("0.00"), debt - to_decimal(fp["monthly_emi"]) * Decimal("0.6")))
        nw = round_inr(cash + ef + investments - debt)
        nw_real = deflate_to_present(nw, req.assumed_inflation_pct, y)
        labels.append(f"Year {y}")
        nom_net_worth.append(to_float_inr(nw))
        real_net_worth.append(to_float_inr(nw_real))
        inv_series.append(to_float_inr(investments))
        cash_series.append(to_float_inr(cash + ef))
        debt_series.append(to_float_inr(debt))

    results = {
        "years": req.years,
        "ending_nominal_net_worth": nom_net_worth[-1],
        "ending_real_net_worth": real_net_worth[-1],
        "ending_investments": inv_series[-1],
        "ending_liquid_cash_and_ef": cash_series[-1],
        "ending_debt": debt_series[-1],
        "note": "All figures are hypothetical deterministic projections; returns are never guaranteed.",
    }
    chart_data = {
        "labels": labels,
        "series": {
            "nominal_net_worth": nom_net_worth,
            "inflation_adjusted_net_worth": real_net_worth,
            "virtual_investments": inv_series,
            "cash_and_emergency": cash_series,
            "debt": debt_series,
        },
    }
    saved = SimulationRepository().save(
        user_id,
        {
            "simulation_type": "financial_time_machine",
            "scenario_type": f"{req.years}y_twin",
            "title": f"{req.years}-Year Financial Digital Twin",
            "input_parameters": req.model_dump(),
            "financial_profile_snapshot": fp,
            "simulation_results": results,
            "chart_data": chart_data,
            "assumptions": {"return_pct": req.assumed_annual_return_pct, "inflation_pct": req.assumed_inflation_pct},
            "warnings": ["Hypothetical projection only; returns are never guaranteed."],
        },
    )
    return {"simulation": saved, "ai_dependency": False}


# 3. Shadow Investment Engine (Virtual Wallet + Synthetic Portfolio + Reconciled Ledger)
def get_shadow_wallet_overview(user_id: str) -> dict[str, Any]:
    w_repo = VirtualWalletRepository()
    p_repo = PortfolioRepository()
    wallet = w_repo.get_or_create_wallet(user_id)
    holdings = p_repo.list_holdings(user_id)
    ledger = w_repo.list_ledger(user_id, limit=50)
    rec = w_repo.reconcile_balance(user_id)
    portfolio_value = round(sum(float(h["current_value"]) for h in holdings), 2)
    return {
        "wallet": wallet,
        "holdings": holdings,
        "portfolio_total_value": portfolio_value,
        "ledger": ledger,
        "reconciliation": rec,
        "synthetic_prices_catalog": [
            {"asset_type": k, "asset_name": v[0], "unit_price": v[1], "price_source": "synthetic_demo"}
            for k, v in SYNTHETIC_ASSET_PRICES.items()
        ],
        "is_virtual": True,
        "ai_dependency": False,
    }


def shadow_deposit(user_id: str, req: VirtualDepositRequest) -> dict[str, Any]:
    VirtualWalletRepository().record_entry(
        user_id=user_id,
        entry_type="virtual_deposit",
        amount=req.amount,
        idempotency_key=req.idempotency_key,
        metadata={"note": "Virtual educational deposit (no real money moved)."},
    )
    return get_shadow_wallet_overview(user_id)


def shadow_invest(user_id: str, req: VirtualInvestRequest) -> dict[str, Any]:
    w_repo = VirtualWalletRepository()
    p_repo = PortfolioRepository()
    wallet = w_repo.get_or_create_wallet(user_id)
    asset_name, unit_price = SYNTHETIC_ASSET_PRICES[req.asset_type]
    if w_repo.gateway.is_live:
        result = w_repo.gateway.raw_client.rpc("invest_virtual_atomic", {
            "p_user_id":user_id, "p_wallet_id":wallet["id"], "p_key":req.idempotency_key,
            "p_amount":req.amount, "p_asset":req.asset_type, "p_name":asset_name, "p_price":unit_price,
        }).execute().data
        return {"ledger_entry": result if isinstance(result, dict) else result[0], **get_shadow_wallet_overview(user_id)}
    store = w_repo.gateway.memory_store
    with store._lock:
        existing = store.select("virtual_wallet_ledger", filters={
            "wallet_id":wallet["id"], "idempotency_key":req.idempotency_key}, is_service_role=True)
        if existing:
            return {"ledger_entry":existing[0], **get_shadow_wallet_overview(user_id)}
        return _buy_virtual(user_id, req, w_repo, p_repo, wallet, asset_name, unit_price)


def _buy_virtual(user_id, req, w_repo, p_repo, wallet, asset_name, unit_price):
    # Deduct atomically first (raises InvalidInputError on insufficient balance)
    ledger_entry = w_repo.record_entry(
        user_id=user_id,
        entry_type="virtual_investment",
        amount=-req.amount,
        idempotency_key=req.idempotency_key,
        metadata={"asset_type": req.asset_type, "price_source": "synthetic_demo"},
    )
    units = round(req.amount / unit_price, 8)
    p_repo.create_holding(
        user_id,
        {
            "wallet_id": wallet["id"],
            "asset_type": req.asset_type,
            "asset_name": asset_name,
            "invested_amount": req.amount,
            "virtual_units": units,
            "purchase_price": unit_price,
            "current_price": unit_price,
            "current_value": req.amount,
            "price_source": "synthetic_demo",
        },
    )
    return {"ledger_entry": ledger_entry, **get_shadow_wallet_overview(user_id)}


def shadow_redeem(user_id: str, req: VirtualInvestRequest) -> dict[str, Any]:
    """Decrease the amount invested in an asset and return virtual cash to the wallet."""
    w_repo = VirtualWalletRepository()
    p_repo = PortfolioRepository()
    wallet = w_repo.get_or_create_wallet(user_id)
    store = None if w_repo.gateway.is_live else w_repo.gateway.memory_store

    def _run():
        if store is not None:
            existing = store.select(
                "virtual_wallet_ledger",
                filters={"wallet_id": wallet["id"], "idempotency_key": req.idempotency_key},
                is_service_role=True,
            )
            if existing:
                return {"ledger_entry": existing[0], **get_shadow_wallet_overview(user_id)}

        holdings = [h for h in p_repo.list_holdings(user_id) if h["asset_type"] == req.asset_type]
        available = sum((Decimal(str(h["current_value"])) for h in holdings), Decimal("0.00")).quantize(Decimal("0.01"))
        target = Decimal(str(req.amount)).quantize(Decimal("0.01"))
        if target > available:
            raise InvalidInputError(
                f"Insufficient invested amount in {req.asset_type} (available: {available})."
            )

        remaining = target
        primary_id = holdings[0]["id"] if holdings else None
        for h in holdings:
            if remaining <= Decimal("0.00"):
                break
            cur_val = Decimal(str(h["current_value"])).quantize(Decimal("0.01"))
            if cur_val <= Decimal("0.00"):
                continue
            deduct = min(cur_val, remaining)
            ratio = (cur_val - deduct) / cur_val
            new_val = float((cur_val - deduct).quantize(Decimal("0.01")))
            new_inv = float((Decimal(str(h["invested_amount"])) * ratio).quantize(Decimal("0.01")))
            new_units = float((Decimal(str(h["virtual_units"])) * ratio).quantize(Decimal("0.00000001")))
            p_repo.update_holding(
                h["id"],
                user_id,
                {
                    "current_value": new_val,
                    "invested_amount": new_inv,
                    "virtual_units": new_units,
                },
            )
            remaining -= deduct

        ledger_entry = w_repo.record_entry(
            user_id=user_id,
            entry_type="virtual_redemption",
            amount=float(target),
            idempotency_key=req.idempotency_key,
            investment_id=primary_id,
            metadata={"asset_type": req.asset_type, "price_source": "synthetic_demo"},
        )
        return {"ledger_entry": ledger_entry, **get_shadow_wallet_overview(user_id)}

    if store is not None:
        with store._lock:
            return _run()
    return _run()


# 4. Adaptive SIP Engine
def save_adaptive_sip_plan(user_id: str, req: AdaptiveSIPPlanRequest) -> dict[str, Any]:
    if req.minimum_amount > req.maximum_amount or not (req.minimum_amount <= req.target_monthly_amount <= req.maximum_amount):
        raise InvalidInputError("target_monthly_amount must be between minimum_amount and maximum_amount.")
    plan = AdaptiveSIPRepository().create_plan(user_id, req.model_dump())
    return {"plan": plan, "ai_dependency": False}


def compute_adaptive_sip_month(user_id: str, req: AdaptiveSIPComputeRequest) -> dict[str, Any]:
    repo = AdaptiveSIPRepository()
    plan = repo.get_active_plan(user_id)
    if plan is None:
        plan = repo.create_plan(
            user_id,
            {
                "plan_name": "Default Adaptive Virtual SIP",
                "target_monthly_amount": 2000.0,
                "minimum_amount": 500.0,
                "maximum_amount": 5000.0,
                "emergency_reserve_months": 3.0,
                "affordability_rules": {},
                "status": "active",
            },
        )
    fp = _require_fp(user_id)
    ef = req.emergency_fund if req.emergency_fund is not None else float(fp["emergency_fund"])
    surplus = max(0.0, req.monthly_income - req.monthly_expenses)
    ef_months = (ef / req.monthly_expenses) if req.monthly_expenses > 0 else 6.0

    target = float(plan["target_monthly_amount"])
    min_amt = float(plan["minimum_amount"])
    max_amt = float(plan["maximum_amount"])
    reserve_req = float(plan["emergency_reserve_months"])

    pause_reason = None
    if surplus <= 0:
        adaptive = 0.0
        pause_reason = "Negative or zero monthly surplus; virtual SIP paused for safety."
    elif ef_months < reserve_req * 0.5:
        adaptive = 0.0
        pause_reason = f"Emergency reserve ({ef_months:.1f}m) critically below {reserve_req:.1f}m threshold."
    elif ef_months < reserve_req:
        adaptive = round(min(max(min_amt, target * 0.5), surplus * 0.5), 2)
        pause_reason = f"Reduced virtual SIP while building emergency reserve toward {reserve_req:.1f}m."
    else:
        adaptive = round(min(surplus, max_amt, max(min_amt, min(target, surplus * 0.35))), 2)

    rec = repo.record_history(
        user_id,
        plan["id"],
        {
            "contribution_month": req.contribution_month,
            "monthly_income": req.monthly_income,
            "monthly_expenses": req.monthly_expenses,
            "available_surplus": round(surplus, 2),
            "fixed_sip_amount": target,
            "adaptive_sip_amount": adaptive,
            "actual_virtual_contribution": adaptive,
            "pause_reason": pause_reason,
            "calculation_details": {"emergency_months": round(ef_months, 2), "reserve_threshold": reserve_req},
        },
    )
    return {
        "plan": plan,
        "latest_calculation": rec,
        "history": repo.list_history(user_id, limit=24),
        "ai_dependency": False,
    }


def get_adaptive_sip_overview(user_id: str) -> dict[str, Any]:
    repo = AdaptiveSIPRepository()
    return {
        "plan": repo.get_active_plan(user_id),
        "history": repo.list_history(user_id, limit=24),
        "ai_dependency": False,
    }


# 5. Financial Analytics Dashboard
VIRTUAL_REWARD_PCT = Decimal("10")


def _wallet_purchase(user_id, payload, tx_repo, w_repo) -> bool:
    """Reserve the full expense before crediting the simulated spare change."""
    wallet = w_repo.get_or_create_wallet(user_id)
    insufficient = "Insufficient virtual wallet balance. Add virtual funds first."
    if w_repo.gateway.is_live:
        result = w_repo.gateway.raw_client.rpc("virtual_purchase_atomic", {
            "p_user_id": user_id, "p_wallet_id": wallet["id"], "p_tx": payload,
        }).execute().data
        if result == "insufficient":
            raise InvalidInputError(insufficient)
        return result == "created"

    store = w_repo.gateway.memory_store
    with store._lock:
        if store.select("transactions", filters={
            "user_id": user_id, "source": payload["source"],
            "external_event_id": payload["external_event_id"],
        }, is_service_role=True):
            return False
        current = w_repo.get_or_create_wallet(user_id)
        if current["virtual_cash_balance"] < payload["amount"]:
            raise InvalidInputError(insufficient)
        row, created = tx_repo.add_transaction(user_id, payload)
        if not created:
            return False
        ledger = store.tables["virtual_wallet_ledger"]
        start = len(ledger)
        try:
            w_repo.record_entry(
                user_id=user_id, entry_type="virtual_adjustment", amount=-row["amount"],
                idempotency_key=f"expense_{row['id']}", transaction_id=row["id"],
                metadata={"reason": "expense"},
            )
            if row["virtual_roundup_amount"]:
                w_repo.record_entry(
                    user_id=user_id, entry_type="roundup_credit", amount=row["virtual_roundup_amount"],
                    idempotency_key=f"roundup_{row['id']}", transaction_id=row["id"],
                    metadata={"source": row["source"]},
                )
        except Exception:
            del ledger[start:]
            store.tables["transactions"].remove(row)
            next(w for w in store.tables["virtual_wallets"] if w["id"] == current["id"]).update(current)
            raise
        return True


def ingest_and_analyse_transactions(user_id: str, req: TransactionIngestRequest) -> dict[str, Any]:
    tx_repo = TransactionRepository()
    w_repo = VirtualWalletRepository()
    inserted_count = 0
    deduped_count = 0
    virtual_reward_added = Decimal("0.00")

    for item in req.transactions:
        if item.payment_method == "virtual_wallet" and (
            len(req.transactions) != 1 or item.transaction_type != "debit"
            or item.source not in ("manual_entry", "synthetic") or not item.credit_virtual_roundup
            or not (item.external_event_id or "").strip()
        ):
            raise InvalidInputError("Submit one virtual purchase with a unique event ID.")

    for item in req.transactions:
        roundup = 0.0
        if item.transaction_type == "debit" and item.credit_virtual_roundup:
            roundup = float(
                (Decimal(str(item.amount)) * VIRTUAL_REWARD_PCT / Decimal("100"))
                .quantize(Decimal("0.01"))
            )
        payload = item.model_dump(exclude={"round_up_unit", "credit_virtual_roundup"})
        payload.update(virtual_roundup_amount=roundup, is_verified=False, is_synthetic=item.source == "synthetic")
        wallet_paid = item.payment_method == "virtual_wallet"
        if wallet_paid:
            created = _wallet_purchase(user_id, payload, tx_repo, w_repo)
        else:
            row, created = tx_repo.add_transaction(user_id, payload)
        if created:
            inserted_count += 1
            if roundup > 0:
                virtual_reward_added += Decimal(str(roundup))
            if not wallet_paid and item.credit_virtual_roundup and roundup > 0:
                w_repo.record_entry(
                    user_id=user_id,
                    entry_type="roundup_credit",
                    amount=roundup,
                    idempotency_key=f"roundup_{row['id']}",
                    transaction_id=row["id"],
                    metadata={"source": item.source},
                )
        else:
            deduped_count += 1

    snapshot = build_analytics_snapshot(user_id, req.period_start, req.period_end)
    return {
        "inserted_count": inserted_count,
        "deduplicated_count": deduped_count,
        "virtual_reward_added": float(virtual_reward_added.quantize(Decimal("0.01"))),
        **snapshot,
    }


def build_analytics_snapshot(user_id: str, period_start: str = "2026-09-01", period_end: str = "2026-11-30") -> dict[str, Any]:
    txs = TransactionRepository().list_for_user(user_id, limit=500)
    a_repo = AnalyticsRepository()
    if not txs:
        return {"snapshot": a_repo.get_latest(user_id), "transactions": [], "ai_dependency": False}

    adapted = [
        {
            "date": str(t["transaction_at"])[:10],
            "amount": float(t["amount"]),
            "type": t["transaction_type"],
            "category": t["category"],
            "description": t.get("merchant_name") or "",
        }
        for t in txs
    ]
    summary = analyse_transactions(adapted)
    anomalies = detect_spending_anomalies(adapted)
    total_roundups = round(sum(float(t.get("virtual_roundup_amount", 0.0)) for t in txs), 2)
    wallet = VirtualWalletRepository().get_or_create_wallet(user_id)
    holdings = PortfolioRepository().list_holdings(user_id)
    portfolio_val = round(sum(float(h["current_value"]) for h in holdings), 2)

    snap = a_repo.save_snapshot(
        user_id,
        {
            "period_start": period_start,
            "period_end": period_end,
            "total_income": summary["total_income"],
            "total_expenses": summary["total_expenses"],
            "total_savings": round(summary["total_income"] - summary["total_expenses"], 2),
            "total_virtual_roundups": total_roundups,
            "spending_categories": summary["spending_categories"],
            "spending_anomalies": anomalies,
            "cashflow_forecast": {
                "projected_monthly_income": round(summary["total_income"] / summary["month_count"], 2),
                "projected_monthly_expenses": round(summary["total_expenses"] / summary["month_count"], 2),
            },
            "portfolio_summary": {
                "virtual_cash_balance": wallet["virtual_cash_balance"],
                "virtual_portfolio_value": portfolio_val,
                "is_virtual": True,
            },
        },
    )
    return {
        "snapshot": snap,
        "transactions": txs[:100],
        "notification_warning": "Notification-reported payments are NEVER treated as bank-verified records.",
        "ai_dependency": False,
    }
