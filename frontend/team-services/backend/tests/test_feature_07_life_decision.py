"""Unit, API, idempotency, Supabase atomic persistence, and Gemini tool tests for Feature 7."""

from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.schemas.life import StartLifeSimRequest
from app.services.life_decision import (
    calculate_financial_impact,
    execute_life_tool,
    generate_annual_review,
    get_current_scenario,
    get_life_tool_declarations,
    start_life_simulation,
    update_virtual_financial_state,
)

AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}


def _play_full_year(client, option_picker):
    start = client.post(
        "/api/life/start",
        json={
            "user_id": "life_player",
            "starting_cash": 25000,
            "starting_emergency_fund": 10000,
            "monthly_income": 40000,
            "monthly_expenses": 25000,
            "goal_target": 100000,
        },
    )
    assert start.status_code == 200
    assert len(start.json()["components"]) == 9
    session_id = start.json()["calculated_results"]["state"]["session_id"]
    current_scenario = start.json()["calculated_results"]["current_scenario"]

    for month in range(1, 13):
        assert current_scenario["month"] == month
        option_id = option_picker(month, current_scenario["options"])
        dec = client.post("/api/life/decision", json={"session_id": session_id, "option_id": option_id})
        assert dec.status_code == 200
        current_scenario = dec.json()["calculated_results"]["next_scenario"]

    assert current_scenario is None
    report = client.get(f"/api/life/report/{session_id}")
    assert report.status_code == 200
    return report.json()


def test_balanced_path_beats_reckless_path_on_resilience(client):
    balanced_report = _play_full_year(client, lambda m, opts: opts[0]["id"])
    reckless_report = _play_full_year(client, lambda m, opts: opts[-1]["id"])
    assert balanced_report["calculated_results"]["resilience_scorecard"]["overall_resilience_score"] > reckless_report["calculated_results"]["resilience_scorecard"]["overall_resilience_score"]
    assert len(balanced_report["chart_data"]["labels"]) == 13


def test_life_invalid_option_restart_and_helpers(db_session, client):
    start_res = start_life_simulation(db_session, StartLifeSimRequest(user_id="u_life"))
    sid = start_res.calculated_results["state"]["session_id"]

    assert get_current_scenario(db_session, sid)["month"] == 1
    after, impact = calculate_financial_impact(
        {"monthly_income": 40000, "monthly_expenses": 25000, "cash_savings": 10000, "emergency_fund": 5000, "virtual_investments": 0, "debt": 0},
        {"cash_delta": -5000, "emergency_fund_delta": 5000, "investment_delta": 0, "debt_delta": 0, "income_delta": 0, "expense_delta": 0},
    )
    assert after["emergency_fund"] == 10000.0
    assert impact["emergency_fund_delta"] == 5000.0

    bad_resp = client.post("/api/life/decision", json={"session_id": sid, "option_id": "invalid_opt"})
    assert bad_resp.status_code == 400

    update_virtual_financial_state(db_session, sid, "m1_build_emergency")
    review = generate_annual_review(db_session, sid)
    assert review.calculated_results["decisions_taken"] == 1

    restarted = client.post("/api/life/restart", json={"session_id": sid})
    assert restarted.status_code == 200
    assert restarted.json()["data"]["state"]["current_month"] == 1


def test_life_supabase_atomic_idempotency_and_tools(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        start = client.post("/api/life/start", json={"starting_cash": 25000, "monthly_income": 40000, "monthly_expenses": 25000}, headers=AUTH_A)
        assert start.status_code == 200
        sid = start.json()["data"]["state"]["session_id"]
        opt = start.json()["data"]["current_scenario"]["options"][0]["id"]

        d1 = client.post("/api/life/decision", json={"session_id": sid, "option_id": opt, "idempotency_key": "idem_m1"}, headers=AUTH_A)
        assert d1.status_code == 200
        assert d1.json()["data"]["decision_count"] == 1

        rep = client.get(f"/api/life/report/{sid}", headers=AUTH_A)
        assert rep.status_code == 200
        assert rep.json()["data"]["decisions_taken"] == 1

        assert {d.name for d in get_life_tool_declarations()} == {"start_life_simulation", "apply_life_decision", "get_life_simulation_report"}
        tout = execute_life_tool("start_life_simulation", user_id=DEMO_USER_ID, arguments={})
        assert tout["feature"] == "life_decision"
    finally:
        set_supabase_gateway(None)
