"""Unit, API, persistence, and Gemini tool tests for Feature 4 — Financial Emergency Simulator."""

from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.schemas.emergency import EmergencyBaseParams
from app.services.emergency_simulator import (
    execute_emergency_tool,
    get_emergency_tool_declarations,
    simulate_business_income_reduction,
    simulate_combined_crisis,
    simulate_inflation,
    simulate_job_loss,
    simulate_medical_emergency,
    simulate_salary_reduction,
    simulate_unexpected_expense,
)

AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}


def _base_params() -> EmergencyBaseParams:
    return EmergencyBaseParams(
        monthly_income=50000,
        essential_expenses=25000,
        discretionary_expenses=8000,
        emi=5000,
        emergency_savings=60000,
        monthly_sip=5000,
        existing_investments=100000,
        emergency_duration_months=3,
        horizon_months=6,
    )


def test_all_seven_emergency_scenarios_deterministic():
    params = _base_params()
    for fn in [
        simulate_job_loss,
        simulate_medical_emergency,
        simulate_salary_reduction,
        simulate_inflation,
        simulate_unexpected_expense,
        simulate_business_income_reduction,
        simulate_combined_crisis,
    ]:
        res = fn(params)
        assert "normal_financial_life" in res["timelines"]
        assert "emergency_unchanged_sip" in res["timelines"]
        assert "emergency_safety_sip_pause" in res["timelines"]
        assert res["shortfall_is_automatic_loan"] is False
        assert len(res["chart_data"]["labels"]) == 6


def test_demo_35k_job_loss_exact_math():
    params = EmergencyBaseParams(
        monthly_income=35000,
        essential_expenses=22000,
        discretionary_expenses=0,
        emi=5000,
        emergency_savings=50000,
        monthly_sip=2000,
        emergency_duration_months=3,
        horizon_months=3,
    )
    res = simulate_job_loss(params)
    # 50,000 / (22,000 + 5,000) = 1.85 months
    assert res["initial_emergency_fund_coverage_months"] == 1.85
    # 3 months x 2,000 SIP paused = 6,000 preserved
    assert res["cash_preserved_by_pausing_sip"] == 6000.0
    assert res["investment_contribution_difference"] == 6000.0
    assert res["emergency_fund_depletion_month_unchanged"] == 2
    assert res["timelines"]["emergency_unchanged_sip"]["max_funding_shortfall"] == 37000.0
    assert res["timelines"]["emergency_safety_sip_pause"]["max_funding_shortfall"] == 31000.0


def test_cash_preserved_equals_paused_sip_times_months():
    params = _base_params()
    res = simulate_job_loss(params)
    paused = res["timelines"]["emergency_safety_sip_pause"]
    expected_preserved = paused["sip_paused_months"] * params.monthly_sip
    assert res["cash_preserved_by_pausing_sip"] == expected_preserved
    assert res["initial_emergency_fund_coverage_months"] == 2.0


def test_emergency_endpoints_persistence_and_tools(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        sc_resp = client.get("/api/emergency/scenarios")
        assert sc_resp.status_code == 200
        assert sc_resp.json()["calculated_results"]["total_scenarios"] == 7

        assert client.get("/api/emergency/history").status_code == 401

        sim_resp = client.post(
            "/api/emergency/simulate",
            json={
                "monthly_income": 35000,
                "essential_expenses": 22000,
                "emi": 5000,
                "emergency_savings": 50000,
                "monthly_sip": 2000,
                "emergency_type": "job_loss",
                "emergency_duration_months": 3,
                "horizon_months": 6,
            },
            headers=AUTH_A,
        )
        assert sim_resp.status_code == 200
        body = sim_resp.json()
        assert body["feature"] == "emergency_simulator"
        assert body["simulation"] is True
        assert len(body["components"]) == 7
        assert body["data"]["persisted_simulation"] is not None

        hist_resp = client.get("/api/emergency/history", headers=AUTH_A)
        assert hist_resp.status_code == 200
        assert hist_resp.json()["data"]["total_records"] >= 1

        cmp_resp = client.post(
            "/api/emergency/compare",
            json={
                "monthly_income": 50000,
                "essential_expenses": 25000,
                "emi": 5000,
                "emergency_savings": 60000,
                "monthly_sip": 5000,
                "scenario_types": ["job_loss", "medical_emergency", "business_income_reduction", "combined_crisis"],
            },
        )
        assert cmp_resp.status_code == 200
        assert len(cmp_resp.json()["calculated_results"]["comparisons"]) == 4

        decls = get_emergency_tool_declarations()
        assert {d.name for d in decls} == {"simulate_financial_emergency", "compare_emergency_scenarios"}
        tout = execute_emergency_tool(
            "simulate_financial_emergency",
            user_id=DEMO_USER_ID,
            arguments={"emergency_type": "business_income_reduction", "monthly_income": 35000},
        )
        assert tout["feature"] == "emergency_simulator"
    finally:
        set_supabase_gateway(None)
