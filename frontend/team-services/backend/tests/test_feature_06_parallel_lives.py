"""Unit, API, Monte Carlo, persistence, and Gemini tool tests for Feature 6 — Parallel Financial Lives."""

from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.services.parallel_lives import (
    calculate_real_value,
    execute_parallel_tool,
    get_parallel_tool_declarations,
    simulate_cash_savings,
    simulate_fd_growth,
    simulate_gold_growth,
    simulate_mutual_fund_growth,
)

AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}


def test_parallel_strategy_functions():
    cash = simulate_cash_savings(50000, 5000, 10, return_pct=3.0, inflation_pct=6.0)
    assert cash["total_contributions"] == 650000.0
    assert cash["inflation_adjusted_final_value"] < cash["post_tax_nominal_final_value"]
    assert len(cash["monthly_series"]) == 120
    assert cash["is_guaranteed"] is False

    real_val = calculate_real_value(179084.77, 6.0, 10)
    assert 99990 <= real_val <= 100010

    fd = simulate_fd_growth(50000, 5000, 10, return_pct=6.8, inflation_pct=6.0)
    assert fd["nominal_final_value"] > cash["nominal_final_value"]
    assert fd["hypothetical_tax_amount"] > 0

    gold = simulate_gold_growth(50000, 5000, 10)
    assert set(gold["scenarios"].keys()) == {"positive", "neutral", "negative"}
    assert gold["is_guaranteed"] is False

    mf = simulate_mutual_fund_growth(50000, 5000, 10)
    assert mf["downside_scenario"]["hypothetical_net_growth"] < 0
    assert mf["is_guaranteed"] is False


def test_parallel_endpoints_monte_carlo_and_tools(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        assert client.get("/api/parallel/history").status_code == 401

        resp = client.post(
            "/api/parallel/compare",
            json={"initial_savings": 100000, "monthly_contribution": 5000, "duration_years": 5, "inflation_rate_pct": 6.0},
            headers=AUTH_A,
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["feature"] == "parallel_lives"
        assert len(body["components"]) == 8
        assert body["data"]["persisted_simulation"] is not None

        sc_resp = client.post(
            "/api/parallel/scenarios",
            json={"initial_savings": 50000, "monthly_contribution": 3000, "duration_years": 5, "run_monte_carlo": True, "monte_carlo_runs": 100, "monte_carlo_seed": 42},
        )
        assert sc_resp.status_code == 200
        mc = sc_resp.json()["data"]["monte_carlo"]
        assert mc["mutual_fund"]["p10_value"] <= mc["mutual_fund"]["p50_median_value"] <= mc["mutual_fund"]["p90_value"]

        hist = client.get("/api/parallel/history", headers=AUTH_A)
        assert hist.status_code == 200
        assert hist.json()["data"]["total_records"] >= 1

        assert {d.name for d in get_parallel_tool_declarations()} == {"compare_parallel_lives", "simulate_return_scenarios"}
        tout = execute_parallel_tool("compare_parallel_lives", user_id=DEMO_USER_ID, arguments={"duration_years": 5})
        assert tout["feature"] == "parallel_lives"
    finally:
        set_supabase_gateway(None)
