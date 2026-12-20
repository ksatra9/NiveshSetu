"""Unit, API, deduplication, auth, and Gemini tool tests for Feature 10 — Personalised Financial Insights."""

from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.services.financial_insights import (
    analyse_income_stability,
    analyse_savings_trends,
    analyse_spending_categories,
    analyse_transactions,
    calculate_financial_metrics,
    calculate_monthly_cashflow,
    calculate_savings_ratio,
    calculate_virtual_roundup_potential,
    detect_spending_anomalies,
    execute_insights_tool,
    get_insights_tool_declarations,
)

AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}


def _sample_txns():
    return [
        {"date": "2026-09-01", "amount": 50000, "type": "credit", "category": "salary", "description": "Salary"},
        {"date": "2026-09-01", "amount": 50000, "type": "credit", "category": "salary", "description": "Salary"},  # duplicate
        {"date": "2026-09-02", "amount": 5000, "type": "transfer", "category": "self_transfer", "description": "Own acct"},  # excluded
        {"date": "2026-09-05", "amount": 10000, "type": "debit", "category": "rent", "description": "Rent"},
        {"date": "2026-09-08", "amount": 5000, "type": "debit", "category": "emi", "description": "EMI"},
        {"date": "2026-09-10", "amount": 493, "type": "debit", "category": "groceries", "description": "Shop 1"},
        {"date": "2026-09-15", "amount": 512, "type": "debit", "category": "dining", "description": "Cafe"},
        {"date": "2026-09-18", "amount": 485, "type": "debit", "category": "transport", "description": "Metro"},
        {"date": "2026-09-22", "amount": 605, "type": "debit", "category": "utilities", "description": "Power"},
        {"date": "2026-09-25", "amount": 18500, "type": "debit", "category": "shopping", "description": "Surprise spike"},
        {"date": "2026-10-01", "amount": 50000, "type": "credit", "category": "salary", "description": "Salary"},
        {"date": "2026-10-05", "amount": 10000, "type": "debit", "category": "rent", "description": "Rent"},
        {"date": "2026-10-12", "amount": 520, "type": "debit", "category": "groceries", "description": "Shop 2"},
    ]


def test_insights_dedup_and_analytics_functions():
    txs = _sample_txns()
    summary = analyse_transactions(txs, round_up_unit=10)
    assert summary["total_income"] == 100000.0  # duplicate salary & transfer excluded!
    assert summary["excluded_non_cashflow_or_duplicates"] == 2
    assert calculate_monthly_cashflow(txs)["monthly_income"] == 50000.0
    assert calculate_savings_ratio(50000, 35000) == 30.0
    assert analyse_income_stability(summary)["stability_label"] == "high"
    assert analyse_spending_categories(txs)
    assert calculate_virtual_roundup_potential(txs, 10)["total_potential_inr"] > 0

    metrics = calculate_financial_metrics(summary, existing_emergency_fund=60000)
    assert metrics["debt_to_income_ratio_pct"] == 5.0

    anomalies = detect_spending_anomalies(txs, z_threshold=1.8)
    assert any(a["category"] == "shopping" and a["amount"] == 18500.0 for a in anomalies)
    assert all("NOT an indicator of fraud" in a["note"] for a in anomalies)

    trends = analyse_savings_trends(txs)
    assert trends["trend_direction"] == "improving"


def test_insights_requires_consent(client):
    resp = client.post(
        "/api/insights/analyse",
        json={"user_id": "u_no_consent", "consent_given": False, "data_source": "synthetic"},
    )
    assert resp.status_code == 400
    assert resp.json()["error_code"] == "CONSENT_REQUIRED"


def test_insights_endpoints_auth_history_and_tools(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        assert client.get("/api/insights/summary").status_code == 401
        assert client.get("/api/insights/history").status_code == 401
        assert client.get("/api/insights/categories").status_code == 401

        resp = client.post(
            "/api/insights/analyse",
            json={
                "user_id": "u_notif",
                "consent_given": True,
                "data_source": "notification_reported",
                "transactions": _sample_txns(),
                "existing_emergency_fund": 50000,
            },
            headers=AUTH_A,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["components"]) == 7
        assert body["data"]["data_source_verified"] is False
        assert any("NOT bank-verified" in w for w in body["warnings"])

        assert client.get("/api/insights/summary", headers=AUTH_A).status_code == 200
        assert client.get("/api/insights/history", headers=AUTH_A).json()["data"]["total_records"] >= 1
        assert client.get("/api/insights/categories", headers=AUTH_A).status_code == 200

        assert {d.name for d in get_insights_tool_declarations()} == {"generate_financial_insights", "get_insights_summary"}
        tout = execute_insights_tool("get_insights_summary", user_id=DEMO_USER_ID, arguments={})
        assert tout["feature"] == "financial_insights"
    finally:
        set_supabase_gateway(None)
