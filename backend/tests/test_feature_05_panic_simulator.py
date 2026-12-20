"""Unit, API, persistence, and Gemini tool tests for Feature 5 — Investment Panic Simulator."""

import pytest
from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.services.panic_simulator import (
    calculate_portfolio_loss,
    calculate_recovery_requirement,
    calculate_required_recovery,
    execute_panic_tool,
    get_panic_tool_declarations,
    simulate_market_paths,
)

AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}


@pytest.mark.parametrize(
    "drop_pct,expected_recovery",
    [(10, 11.11), (20, 25.0), (30, 42.86), (40, 66.67), (50, 100.0)],
)
def test_all_crash_levels_and_recovery_math(drop_pct, expected_recovery):
    loss = calculate_portfolio_loss(100000, drop_pct)
    assert loss["crashed_value"] == 100000 * (1 - drop_pct / 100)
    assert loss["percentage_loss"] == float(drop_pct)
    assert calculate_recovery_requirement(drop_pct)["required_gain_pct_to_recover"] == pytest.approx(expected_recovery, abs=0.01)
    assert calculate_required_recovery(drop_pct)["required_gain_pct_to_recover"] == pytest.approx(expected_recovery, abs=0.01)


def test_simulate_market_paths_all_five_and_tx_costs():
    res = simulate_market_paths(7000, decision="continue_holding", horizon_months=12)
    assert set(res["paths"].keys()) == {
        "fast_recovery",
        "slow_recovery",
        "partial_recovery",
        "sideways_market",
        "further_decline",
    }
    assert res["paths"]["further_decline"]["ending_value"] < 7000
    assert res["paths"]["fast_recovery"]["ending_value"] > 7000

    sold = simulate_market_paths(7000, decision="sell_investments", transaction_cost_pct=1.0, horizon_months=12)
    assert sold["transaction_costs_inr"] == 70.0
    assert sold["paths"]["fast_recovery"]["ending_value"] == 6930.0


def test_panic_endpoints_history_and_tools(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        assert client.get("/api/panic/history").status_code == 401

        sim_resp = client.post(
            "/api/panic/simulate",
            json={"portfolio_initial_value": 10000, "crash_percentage": 30},
            headers=AUTH_A,
        )
        assert sim_resp.status_code == 200
        sbody = sim_resp.json()
        assert sbody["data"]["loss_metrics"]["crashed_value"] == 7000.0
        assert sbody["data"]["unrealised_loss"] == 3000.0
        assert sbody["data"]["recovery_requirement"]["required_gain_pct_to_recover"] == pytest.approx(42.86, abs=0.01)
        assert len(sbody["components"]) == 7

        sell_resp = client.post(
            "/api/panic/decision",
            json={
                "portfolio_initial_value": 100000,
                "crash_percentage": 30,
                "decision": "sell_investments",
            },
        )
        assert sell_resp.status_code == 200
        assert sell_resp.json()["calculated_results"]["realised_loss"] == 30000.0
        assert sell_resp.json()["calculated_results"]["unrealised_loss"] == 0.0

        liq_resp = client.post(
            "/api/panic/decision",
            json={
                "portfolio_initial_value": 100000,
                "crash_percentage": 20,
                "decision": "review_liquidity_requirements",
            },
        )
        assert liq_resp.status_code == 200

        warn_resp = client.post(
            "/api/panic/decision",
            json={
                "portfolio_initial_value": 100000,
                "crash_percentage": 20,
                "decision": "invest_additional",
                "additional_investment": 10000,
                "emergency_fund_months": 1.0,
            },
        )
        assert any("less than 3 months" in w for w in warn_resp.json()["warnings"])

        cmp_resp = client.post(
            "/api/panic/compare",
            json={"portfolio_initial_value": 10000, "crash_percentage": 30, "additional_investment": 2000},
        )
        assert cmp_resp.status_code == 200
        assert len(cmp_resp.json()["data"]["comparisons"]) == 3

        hist_resp = client.get("/api/panic/history", headers=AUTH_A)
        assert hist_resp.status_code == 200
        assert hist_resp.json()["data"]["total_records"] >= 1

        assert {d.name for d in get_panic_tool_declarations()} == {"simulate_market_crash", "evaluate_panic_decision"}
        tout = execute_panic_tool(
            "simulate_market_crash",
            user_id=DEMO_USER_ID,
            arguments={"portfolio_initial_value": 10000, "crash_percentage": 30},
        )
        assert tout["data"]["loss_metrics"]["crashed_value"] == 7000.0
    finally:
        set_supabase_gateway(None)
