"""Unit, API, CRUD, auth isolation, and Gemini tool tests for Feature 9 — Financial Goal Planning."""

import pytest
from app.core.exceptions import ConsentRequiredError
from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.services.goal_planning import (
    calculate_future_goal_cost,
    calculate_goal_cost,
    calculate_goal_funding_gap,
    calculate_required_contribution,
    estimate_goal_completion,
    execute_goal_tool,
    get_goal_tool_declarations,
)

USER_B_ID = "99999999-0000-4000-8000-000000000099"
AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}
AUTH_B = {"Authorization": f"Bearer demo_token:{USER_B_ID}"}


def test_goal_cost_gap_and_required_contribution():
    cost = calculate_goal_cost(100000, 6.0, 10)
    assert cost == calculate_future_goal_cost(100000, 6.0, 10)
    assert cost["future_inflation_adjusted_cost"] == pytest.approx(179084.77, abs=10.0)
    assert calculate_required_contribution(120000, 0, 0, 1) == pytest.approx(10000.0, abs=0.5)
    assert calculate_goal_funding_gap(120000, 96000)["funding_gap"] == 24000.0


def test_estimate_goal_completion_zero_and_negative_return():
    est = estimate_goal_completion(120000, 0, 8000, 0, 1, monthly_income=40000, monthly_expenses=25000)
    assert est["projected_corpus_at_target"] == 96000.0
    assert est["funding_gap"] == 24000.0
    assert est["on_track"] is False
    assert est["estimated_completion_months"] == 15
    assert est["affordability"]["affordability_rating"] == "moderate_stretch"

    neg = estimate_goal_completion(120000, 50000, 2000, -5.0, 3)
    assert neg["projected_corpus_at_target"] >= 0.0


@pytest.mark.parametrize(
    "goal_type",
    ["vehicle", "education", "house", "emergency_savings", "marriage", "retirement", "business", "custom"],
)
def test_goal_simulate_endpoint_all_types(client, goal_type):
    resp = client.post(
        "/api/goals/simulate",
        json={
            "goal_type": goal_type,
            "target_amount": 300000,
            "existing_savings": 50000,
            "target_duration_years": 5,
            "monthly_contribution": 3500,
            "assumed_inflation_pct": 6.0,
            "hypothetical_return_pct": 10.0,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["feature"] == "goal_planning"
    assert body["calculated_results"]["goal_type"] == goal_type
    assert len(body["components"]) == 8
    assert len(body["chart_data"]["labels"]) == 5


def test_goal_crud_isolation_compare_and_tools(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        assert client.get("/api/goals").status_code == 401

        created = client.post(
            "/api/goals",
            json={"goal_name": "Bike Fund", "goal_type": "vehicle", "target_amount": 120000, "current_savings": 20000, "monthly_contribution": 4000},
            headers=AUTH_A,
        )
        assert created.status_code == 200
        gid = created.json()["data"]["goal"]["id"]

        listed_a = client.get("/api/goals", headers=AUTH_A)
        assert any(g["id"] == gid for g in listed_a.json()["data"]["goals"])
        listed_b = client.get("/api/goals", headers=AUTH_B)
        assert all(g["id"] != gid for g in listed_b.json()["data"]["goals"])

        patched = client.patch(f"/api/goals/{gid}", json={"current_savings": 30000}, headers=AUTH_A)
        assert patched.status_code == 200
        assert patched.json()["data"]["goal"]["current_savings"] == 30000

        assert client.patch(f"/api/goals/{gid}", json={"current_savings": 1}, headers=AUTH_B).status_code == 404
        assert client.delete(f"/api/goals/{gid}", headers=AUTH_A).status_code == 200

        cmp_resp = client.post(
            "/api/goals/compare",
            json={"goal_type": "education", "target_amount": 500000, "existing_savings": 25000, "target_duration_years": 8, "monthly_contribution": 4000},
        )
        assert cmp_resp.status_code == 200
        assert any(r["hypothetical_return_pct"] < 0 for r in cmp_resp.json()["data"]["return_rate_scenarios"])

        assert {d.name for d in get_goal_tool_declarations()} == {"simulate_goal_plan", "compare_goal_scenarios", "create_financial_goal"}
        with pytest.raises(ConsentRequiredError):
            execute_goal_tool("create_financial_goal", user_id=DEMO_USER_ID, arguments={"goal_name": "House", "target_amount": 500000, "user_confirmed": False})
        ok = execute_goal_tool("create_financial_goal", user_id=DEMO_USER_ID, arguments={"goal_name": "House", "target_amount": 500000, "user_confirmed": True})
        assert ok["data"]["goal"]["goal_name"] == "House"
    finally:
        set_supabase_gateway(None)
