"""Feature 10 — Personalised Financial Insights using Pandas & NumPy statistics."""

import json
import math
from typing import Any
import numpy as np
import pandas as pd
from sqlalchemy import desc, select
from sqlalchemy.orm import Session
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.data_loader import load_json_dataset
from app.core.exceptions import InvalidInputError, ResourceNotFoundError
from app.core.safety_rules import get_data_source_warnings, require_consent
from app.database.repositories import FinancialProfileRepository, InsightRepository, TransactionRepository
from app.models.db_models import FinancialInsightRecord
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.insights import InsightsAnalyseRequest

INSIGHTS_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's Personalised Financial Insights educator. "
    "Strict rules: 1) Explain ONLY the validated statistical metrics provided. "
    "2) Never describe unusual spending deviations as fraud. "
    "3) Remind users that notification-reported data is NOT bank-verified. "
    "4) Use calm, non-judgmental language."
)

_EXCLUDED_TYPES = {"transfer", "refund"}
_EXCLUDED_CATEGORIES = {"self_transfer", "internal_transfer", "refund", "virtual_wallet", "virtual_roundup"}


def _clean_transactions(transactions: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Exclude transfers, refunds, virtual wallet movements, and duplicate records."""
    cleaned: list[dict[str, Any]] = []
    seen: set[tuple] = set()
    excluded = 0
    for tx in transactions:
        t_type = str(tx.get("type") or tx.get("transaction_type") or "").lower().strip()
        cat = str(tx.get("category") or "").lower().strip()
        if tx.get("is_virtual") or t_type in _EXCLUDED_TYPES or cat in _EXCLUDED_CATEGORIES:
            excluded += 1
            continue
        ext_id = tx.get("external_event_id")
        date_val = str(tx.get("date") or str(tx.get("transaction_at", ""))[:10])
        amt = round(float(tx.get("amount", 0)), 2)
        desc_val = str(tx.get("description") or tx.get("merchant_name") or "").strip().lower()
        key = ("ext", ext_id) if ext_id else ("sig", date_val, amt, t_type, cat, desc_val)
        if key in seen:
            excluded += 1
            continue
        seen.add(key)
        cleaned.append({
            "date": date_val,
            "amount": amt,
            "type": t_type,
            "category": cat or "other",
            "description": str(tx.get("description") or tx.get("merchant_name") or ""),
            "channel": str(tx.get("channel") or tx.get("payment_method") or "upi"),
        })
    return cleaned, excluded


def _to_dataframe(transactions: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame(transactions)
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    df["date_dt"] = pd.to_datetime(df["date"], errors="coerce")
    df["month"] = df["date_dt"].dt.to_period("M").astype(str)
    df["category"] = df["category"].astype(str).str.lower().str.strip()
    df["type"] = df["type"].astype(str).str.lower().str.strip()
    return df


def analyse_transactions(transactions: list[dict[str, Any]], round_up_unit: int = 10) -> dict[str, Any]:
    if not transactions:
        raise InvalidInputError("At least one transaction is required for analysis.")
    cleaned, excluded_count = _clean_transactions(transactions)
    if not cleaned:
        raise InvalidInputError("No eligible credit/debit transactions remain after excluding transfers, refunds, and duplicates.")

    df = _to_dataframe(cleaned)
    credits = df[df["type"] == "credit"]
    debits = df[df["type"] == "debit"].copy()

    monthly_income_s = credits.groupby("month")["amount"].sum() if not credits.empty else pd.Series(dtype=float)
    monthly_expense_s = debits.groupby("month")["amount"].sum() if not debits.empty else pd.Series(dtype=float)
    months = sorted(set(monthly_income_s.index).union(set(monthly_expense_s.index)))

    total_income = float(credits["amount"].sum()) if not credits.empty else 0.0
    total_expenses = float(debits["amount"].sum()) if not debits.empty else 0.0
    total_emi = float(debits[debits["category"].isin(["emi", "debt", "loan"])]["amount"].sum()) if not debits.empty else 0.0

    cat_totals = (
        debits.groupby("category")["amount"].sum().sort_values(ascending=False)
        if not debits.empty
        else pd.Series(dtype=float)
    )
    spending_categories = [
        {
            "category": str(cat),
            "total_amount": round(float(val), 2),
            "share_pct": round((float(val) / total_expenses * 100.0), 2) if total_expenses > 0 else 0.0,
        }
        for cat, val in cat_totals.items()
    ]

    if not debits.empty:
        unit = float(round_up_unit)
        round_ups = debits["amount"].apply(lambda x: (math.ceil(x / unit) * unit - x) if x % unit != 0 else 0.0)
        total_round_up = round(float(round_ups.sum()), 2)
        monthly_round_up = round(total_round_up / max(len(months), 1), 2)
    else:
        total_round_up = 0.0
        monthly_round_up = 0.0

    return {
        "months_covered": months,
        "month_count": max(len(months), 1),
        "total_transactions": int(len(df)),
        "excluded_non_cashflow_or_duplicates": excluded_count,
        "total_income": round(total_income, 2),
        "total_expenses": round(total_expenses, 2),
        "total_emi_payments": round(total_emi, 2),
        "monthly_income_series": {m: round(float(monthly_income_s.get(m, 0.0)), 2) for m in months},
        "monthly_expense_series": {m: round(float(monthly_expense_s.get(m, 0.0)), 2) for m in months},
        "spending_categories": spending_categories,
        "virtual_round_up_savings": {
            "round_up_unit_inr": round_up_unit,
            "total_potential_inr": total_round_up,
            "monthly_avg_potential_inr": monthly_round_up,
        },
    }


def calculate_monthly_cashflow(transactions: list[dict[str, Any]]) -> dict[str, Any]:
    s = analyse_transactions(transactions)
    n = max(s["month_count"], 1)
    return {
        "monthly_income": round(s["total_income"] / n, 2),
        "monthly_expenses": round(s["total_expenses"] / n, 2),
        "monthly_surplus": round((s["total_income"] - s["total_expenses"]) / n, 2),
        "months_covered": s["months_covered"],
    }


def calculate_savings_ratio(monthly_income: float, monthly_expenses: float) -> float:
    return round(((monthly_income - monthly_expenses) / monthly_income) * 100.0, 2) if monthly_income > 0 else 0.0


def analyse_spending_categories(transactions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return analyse_transactions(transactions)["spending_categories"]


def calculate_virtual_roundup_potential(transactions: list[dict[str, Any]], round_up_unit: int = 10) -> dict[str, Any]:
    return analyse_transactions(transactions, round_up_unit=round_up_unit)["virtual_round_up_savings"]


def analyse_income_stability(tx_summary: dict[str, Any]) -> dict[str, Any]:
    inc_vals = np.array(list(tx_summary["monthly_income_series"].values()), dtype=float)
    if len(inc_vals) >= 2 and np.mean(inc_vals) > 0:
        cv = float(np.std(inc_vals, ddof=0) / np.mean(inc_vals))
        stability_score = round(max(0.0, min(100.0, (1.0 - cv) * 100.0)), 1)
        stability_label = "high" if cv < 0.1 else ("moderate" if cv < 0.3 else "low")
    else:
        cv = 0.0
        stability_score = 70.0 if len(inc_vals) == 1 else 0.0
        stability_label = "insufficient_history_single_period" if len(inc_vals) == 1 else "insufficient_data"
    return {
        "coefficient_of_variation": round(cv, 3),
        "stability_score": stability_score,
        "stability_label": stability_label,
        "months_sampled": int(len(inc_vals)),
    }


def calculate_financial_metrics(tx_summary: dict[str, Any], existing_emergency_fund: float = 0.0) -> dict[str, Any]:
    n_months = max(int(tx_summary["month_count"]), 1)
    avg_income = tx_summary["total_income"] / n_months
    avg_expense = tx_summary["total_expenses"] / n_months
    avg_emi = tx_summary.get("total_emi_payments", 0.0) / n_months
    surplus = avg_income - avg_expense
    savings_ratio = calculate_savings_ratio(avg_income, avg_expense)
    dti = (avg_emi / avg_income * 100.0) if avg_income > 0 else 0.0
    ef_coverage = (existing_emergency_fund / avg_expense) if avg_expense > 0 else None

    return {
        "monthly_income": round(avg_income, 2),
        "monthly_expenses": round(avg_expense, 2),
        "monthly_surplus": round(surplus, 2),
        "savings_ratio_pct": savings_ratio,
        "debt_to_income_ratio_pct": round(dti, 2),
        "emergency_fund_coverage_months": round(ef_coverage, 2) if ef_coverage is not None else None,
        "income_stability": analyse_income_stability(tx_summary),
        "virtual_round_up_potential_monthly": tx_summary["virtual_round_up_savings"]["monthly_avg_potential_inr"],
    }


def detect_spending_anomalies(transactions: list[dict[str, Any]], z_threshold: float = 2.0) -> list[dict[str, Any]]:
    if not transactions:
        return []
    cleaned, _ = _clean_transactions(transactions)
    if not cleaned:
        return []
    df = _to_dataframe(cleaned)
    debits = df[df["type"] == "debit"].copy()
    if len(debits) < 4:
        return []

    amounts = debits["amount"].to_numpy(dtype=float)
    mean_val = float(np.mean(amounts))
    std_val = float(np.std(amounts, ddof=0))
    q1, q3 = np.percentile(amounts, [25, 75])
    iqr = float(q3 - q1)
    upper_iqr = float(q3 + 1.5 * iqr)

    anomalies: list[dict[str, Any]] = []
    for _, row in debits.iterrows():
        amt = float(row["amount"])
        if row["category"] in {"rent", "emi"}:
            continue
        z = (amt - mean_val) / std_val if std_val > 0 else 0.0
        if (std_val > 0 and z >= z_threshold) or (iqr > 0 and amt > upper_iqr and amt > mean_val * 1.5):
            anomalies.append({
                "date": str(row["date"]),
                "category": str(row["category"]),
                "amount": round(amt, 2),
                "description": str(row.get("description", "")),
                "z_score": round(z, 2),
                "note": "Statistical spending deviation only — NOT an indicator of fraud.",
                "reason": (
                    f"Transaction of INR {amt:,.2f} stands well above typical non-rent spending "
                    f"(mean INR {mean_val:,.2f})."
                ),
            })
    return anomalies


def analyse_savings_trends(transactions: list[dict[str, Any]]) -> dict[str, Any]:
    summary = analyse_transactions(transactions)
    months = summary["months_covered"]
    incomes = [summary["monthly_income_series"][m] for m in months]
    expenses = [summary["monthly_expense_series"][m] for m in months]
    surpluses = [round(i - e, 2) for i, e in zip(incomes, expenses)]
    rates = [round((s / i * 100.0), 2) if i > 0 else 0.0 for s, i in zip(surpluses, incomes)]

    if len(rates) >= 2:
        delta = rates[-1] - rates[0]
        direction = "improving" if delta > 3.0 else ("declining" if delta < -3.0 else "stable")
    else:
        direction = "insufficient_history"

    return {
        "labels": months,
        "income": incomes,
        "expenses": expenses,
        "surplus": surpluses,
        "savings_ratio_pct": rates,
        "trend_direction": direction,
    }


def _build_insight_components(
    metrics: dict[str, Any],
    categories: list[dict[str, Any]],
    trends: dict[str, Any],
    anomalies: list[dict[str, Any]],
    explanation: str,
) -> list[dict[str, Any]]:
    return validate_safe_components([
        {"type": "monthly_financial_summary", "metrics": metrics},
        {"type": "spending_category_chart", "categories": categories},
        {
            "type": "income_vs_expense_chart",
            "chart_data": {"labels": trends["labels"], "series": {"income": trends["income"], "expenses": trends["expenses"]}},
        },
        {
            "type": "savings_trend_chart",
            "trend_direction": trends["trend_direction"],
            "chart_data": {"labels": trends["labels"], "series": {"surplus": trends["surplus"], "savings_ratio_pct": trends["savings_ratio_pct"]}},
        },
        {"type": "financial_insight_card", "text": explanation},
        {"type": "unusual_spending_explanation", "anomalies": anomalies, "note": "Statistical deviations only, NOT fraud."},
        {"type": "emergency_fund_indicator", "coverage_months": metrics.get("emergency_fund_coverage_months")},
    ])


def _resolve_transactions(request: InsightsAnalyseRequest, authenticated_user_id: str | None) -> tuple[list[dict[str, Any]], float]:
    if request.transactions:
        return [t.model_dump() for t in request.transactions], request.existing_emergency_fund
    if request.use_demo_persona_id:
        all_txns = load_json_dataset("synthetic_transactions.json")
        if request.use_demo_persona_id not in all_txns:
            raise ResourceNotFoundError(f"Synthetic persona '{request.use_demo_persona_id}' not found.")
        profiles = load_json_dataset("synthetic_profiles.json")
        p_ef = next(
            (p["existing_emergency_fund"] for p in profiles if p["persona_id"] == request.use_demo_persona_id),
            request.existing_emergency_fund,
        )
        return all_txns[request.use_demo_persona_id], (request.existing_emergency_fund or p_ef)
    if authenticated_user_id:
        sb_txns = TransactionRepository().list_for_user(authenticated_user_id, limit=200)
        if sb_txns:
            fp = FinancialProfileRepository().get_by_user(authenticated_user_id)
            ef = request.existing_emergency_fund or float((fp or {}).get("emergency_fund", 0))
            return sb_txns, ef
    if request.manual_summary:
        inc = float(request.manual_summary.get("monthly_income", 0))
        exp = float(request.manual_summary.get("monthly_expenses", 0))
        emi = float(request.manual_summary.get("emi", 0))
        txs = [{"date": "2026-11-01", "amount": max(inc, 0.01), "type": "credit", "category": "salary", "description": "Manual income"}]
        if exp > 0:
            txs.append({"date": "2026-11-05", "amount": exp, "type": "debit", "category": "essentials", "description": "Manual expenses"})
        if emi > 0:
            txs.append({"date": "2026-11-07", "amount": emi, "type": "debit", "category": "emi", "description": "Manual EMI"})
        return txs, request.existing_emergency_fund
    all_txns = load_json_dataset("synthetic_transactions.json")
    return all_txns["salaried_starter"], (request.existing_emergency_fund or 40000.0)


def generate_financial_insights(
    db: Session | None,
    request: InsightsAnalyseRequest,
    gemini_client: GeminiClient | None = None,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    require_consent(request.consent_given, purpose="analysing financial transactions and cashflow")
    effective_user = authenticated_user_id or request.user_id or "demo_user"

    txs, ef_amount = _resolve_transactions(request, authenticated_user_id)
    tx_summary = analyse_transactions(txs, round_up_unit=request.round_up_unit)
    metrics = calculate_financial_metrics(tx_summary, existing_emergency_fund=ef_amount)
    anomalies = detect_spending_anomalies(txs)
    trends = analyse_savings_trends(txs)

    warnings = get_data_source_warnings(request.data_source)
    if anomalies:
        warnings.append("Unusual spending items are statistical deviations only, NOT fraud alerts.")

    fallback = (
        f"Average monthly income is INR {metrics['monthly_income']:,.2f} vs expenses INR "
        f"{metrics['monthly_expenses']:,.2f}, giving a monthly surplus of INR {metrics['monthly_surplus']:,.2f} "
        f"({metrics['savings_ratio_pct']:.1f}% savings ratio). Income stability is "
        f"'{metrics['income_stability']['stability_label']}', DTI is {metrics['debt_to_income_ratio_pct']:.1f}%, "
        f"and {len(anomalies)} unusual spend(s) were noted. Virtual INR {request.round_up_unit} round-ups "
        f"could save about INR {metrics['virtual_round_up_potential_monthly']:,.2f}/month."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Convert these metrics into calm, non-judgmental insights in '{request.preferred_language}' "
        f"without altering numbers or calling unusual spending fraud:\n{metrics}\nAnomalies: {anomalies}\nTrend: {trends['trend_direction']}",
        fallback_text=fallback,
        system_instruction=INSIGHTS_SYSTEM_INSTRUCTION,
    )
    if not used_live:
        warnings.append("Using deterministic summary insight (live Gemini API not active).")

    components = _build_insight_components(metrics, tx_summary["spending_categories"], trends, anomalies, explanation)

    if authenticated_user_id:
        InsightRepository().save(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "insight_type": "monthly_summary",
                "title": "Personalised Cashflow & Spending Insight",
                "description": explanation,
                "severity": "warning" if anomalies else "info",
                "supporting_metrics": metrics,
                "educational_action": "Review discretionary categories and build a 3–6 month emergency buffer.",
                "period_start": trends["labels"][0] if trends["labels"] else None,
                "period_end": trends["labels"][-1] if trends["labels"] else None,
            },
        )
    elif db is not None:
        rec = FinancialInsightRecord(
            user_id=effective_user,
            data_source=request.data_source,
            metrics_json=json.dumps(metrics),
            anomalies_json=json.dumps(anomalies),
            trends_json=json.dumps(trends),
            insights_text=explanation,
        )
        db.add(rec)
        db.commit()

    chart_data = {
        "labels": trends["labels"],
        "series": {
            "income": trends["income"],
            "expenses": trends["expenses"],
            "surplus": trends["surplus"],
            "savings_ratio_pct": trends["savings_ratio_pct"],
        },
    }
    return build_response(
        feature="financial_insights",
        input_assumptions={
            "user_id": effective_user,
            "data_source": request.data_source,
            "consent_given": request.consent_given,
            "round_up_unit": request.round_up_unit,
            "existing_emergency_fund": ef_amount,
        },
        calculated_results={
            "metrics": metrics,
            "spending_categories": tx_summary["spending_categories"],
            "excluded_non_cashflow_or_duplicates": tx_summary["excluded_non_cashflow_or_duplicates"],
            "virtual_round_up_savings": tx_summary["virtual_round_up_savings"],
            "spending_anomalies": anomalies,
            "savings_trends": trends,
            "data_source_verified": request.data_source == "consented_statement",
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data=chart_data,
        components=components,
        warnings=warnings,
    )


def get_insights_summary(
    db: Session | None,
    user_id: str,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    if authenticated_user_id:
        items = InsightRepository().list_for_user(authenticated_user_id, limit=1)
        if not items:
            return build_response(
                feature="financial_insights",
                input_assumptions={"user_id": authenticated_user_id},
                calculated_results={"metrics": None, "summary": None},
                educational_explanation="No saved financial insights yet. Run POST /api/insights/analyse with consent.",
            )
        top = items[0]
        return build_response(
            feature="financial_insights",
            input_assumptions={"user_id": authenticated_user_id},
            calculated_results={"metrics": top.get("supporting_metrics", {}), "insight": top},
            educational_explanation=top.get("description", ""),
        )

    assert db is not None
    rec = db.scalar(
        select(FinancialInsightRecord)
        .where(FinancialInsightRecord.user_id == user_id)
        .order_by(desc(FinancialInsightRecord.created_at), desc(FinancialInsightRecord.id))
    )
    if rec is None:
        raise ResourceNotFoundError(f"No financial insight summary found for user '{user_id}'.")

    warnings = get_data_source_warnings(rec.data_source)
    return build_response(
        feature="financial_insights",
        input_assumptions={"user_id": user_id, "data_source": rec.data_source},
        calculated_results={
            "metrics": json.loads(rec.metrics_json),
            "spending_anomalies": json.loads(rec.anomalies_json),
            "savings_trends": json.loads(rec.trends_json),
            "recorded_at": rec.created_at.isoformat() if rec.created_at else None,
        },
        educational_explanation=rec.insights_text,
        warnings=warnings,
    )


def get_insights_history(user_id: str, *, limit: int = 20) -> FeatureResponse:
    items = InsightRepository().list_for_user(user_id, limit=limit)
    return build_response(
        feature="financial_insights",
        input_assumptions={"limit": limit},
        calculated_results={"history": items, "total_records": len(items)},
        educational_explanation=f"Retrieved {len(items)} saved financial insight record(s).",
    )


def get_insights_categories(user_id: str) -> FeatureResponse:
    txns = TransactionRepository().list_for_user(user_id, limit=200)
    if not txns:
        return build_response(
            feature="financial_insights",
            input_assumptions={},
            calculated_results={"categories": [], "total_categories": 0},
            educational_explanation="No transaction records found yet for spending category breakdown.",
        )
    cats = analyse_spending_categories(txns)
    return build_response(
        feature="financial_insights",
        input_assumptions={},
        calculated_results={"categories": cats, "total_categories": len(cats)},
        educational_explanation=f"Computed spending share across {len(cats)} categories.",
    )
