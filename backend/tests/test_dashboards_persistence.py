"""Tests for the 5 standalone dashboards confirming ZERO dependency on Gemini or Sarvam AI."""

from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway

AUTH_HEADERS = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}


def test_readiness_tracks_profile_changes_only(client):
    headers = {"Authorization": "Bearer demo_token:new-profile"}
    path = "/api/dashboards/readiness"
    assert client.get(path, headers=headers).status_code == 400
    profile = {"monthly_income": 0, "monthly_essential_expenses": 20000,
               "monthly_emi": 5000, "emergency_fund": 75000}

    def update():
        assert client.put("/api/financial-profile", headers=headers, json=profile).status_code == 200
        return client.get(path, headers=headers)

    assert update().status_code == 400
    profile["monthly_income"] = 40000
    first = update().json()["latest"]
    assert first["emergency_coverage_months"] == 3
    assert first["monthly_surplus"] == 15000
    assert first["debt_to_income_ratio"] == 0.125
    assert first["readiness_score"] == 75.5
    assert len(client.get(path, headers=headers).json()["history"]) == 1
    profile["monthly_discretionary_expenses"] = 16000
    changed = update().json()
    assert changed["latest"]["monthly_surplus"] == -1000
    assert changed["latest"]["readiness_score"] == 50.5
    assert len(changed["history"]) == 2


def test_all_five_dashboards_work_without_ai(client, mock_gemini):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        # Clear mock call history before testing dashboards
        mock_gemini.calls.clear()

        # 1. Financial Readiness Engine
        r1 = client.get("/api/dashboards/readiness", headers=AUTH_HEADERS)
        assert r1.status_code == 200
        assert r1.json()["ai_dependency"] is False
        assert 0 <= r1.json()["latest"]["readiness_score"] <= 100

        # 2. Financial Digital Twin (saved in simulations as financial_time_machine)
        r2 = client.post("/api/dashboards/digital-twin", json={"years": 5, "assumed_annual_return_pct": 8.0}, headers=AUTH_HEADERS)
        assert r2.status_code == 200
        assert r2.json()["simulation"]["simulation_type"] == "financial_time_machine"
        assert r2.json()["simulation"]["is_hypothetical"] is True

        # 3. Shadow Investment Engine (deposit + invest + reconcile)
        r3_dep = client.post(
            "/api/dashboards/shadow-wallet/deposit",
            json={"amount": 500, "idempotency_key": "test_dep_500"},
            headers=AUTH_HEADERS,
        )
        assert r3_dep.status_code == 200
        assert r3_dep.json()["reconciliation"]["is_reconciled"] is True

        r3_inv = client.post(
            "/api/dashboards/shadow-wallet/invest",
            json={"asset_type": "gold_synthetic", "amount": 300, "idempotency_key": "test_inv_300"},
            headers=AUTH_HEADERS,
        )
        assert r3_inv.status_code == 200
        assert r3_inv.json()["reconciliation"]["is_reconciled"] is True
        assert any(h["price_source"] == "synthetic_demo" for h in r3_inv.json()["holdings"])

        # 4. Adaptive SIP Engine
        r4_plan = client.post(
            "/api/dashboards/adaptive-sip/plan",
            json={"plan_name": "Safety Plan", "target_monthly_amount": 2000, "minimum_amount": 500, "maximum_amount": 5000, "emergency_reserve_months": 3.0},
            headers=AUTH_HEADERS,
        )
        assert r4_plan.status_code == 200
        r4_calc = client.post(
            "/api/dashboards/adaptive-sip/compute",
            json={"contribution_month": "2026-12-01", "monthly_income": 35000, "monthly_expenses": 25000, "emergency_fund": 20000},
            headers=AUTH_HEADERS,
        )
        assert r4_calc.status_code == 200
        assert r4_calc.json()["latest_calculation"]["pause_reason"] is not None

        # 5. Financial Analytics Dashboard (dedup + unverified notification + round-up credit)
        r5 = client.post(
            "/api/dashboards/analytics/transactions",
            json={
                "transactions": [
                    {"external_event_id": "notif_1", "amount": 243, "transaction_type": "debit", "category": "dining", "source": "paytm_notification"},
                    {"external_event_id": "notif_1", "amount": 243, "transaction_type": "debit", "category": "dining", "source": "paytm_notification"},
                ]
            },
            headers=AUTH_HEADERS,
        )
        assert r5.status_code == 200
        body5 = r5.json()
        assert body5["inserted_count"] == 1
        assert body5["deduplicated_count"] == 1
        assert all(not (t["source"] == "paytm_notification" and t["is_verified"]) for t in body5["transactions"])

        # Confirm ZERO Gemini calls occurred across all 5 dashboards!
        assert mock_gemini.calls == []
    finally:
        set_supabase_gateway(None)


def test_dashboards_require_auth(client):
    assert client.get("/api/dashboards/readiness").status_code == 401
    assert client.get("/api/dashboards/shadow-wallet").status_code == 401
    assert client.get("/api/dashboards/analytics").status_code == 401
