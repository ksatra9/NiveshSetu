"""Unit, API, security, persistence, and Gemini tool tests for Feature 8 — Investment Scam Awareness."""

from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.services.scam_awareness import (
    analyse_suspicious_message,
    calculate_scam_awareness_score,
    evaluate_scam_decision,
    execute_scam_tool,
    get_scam_scenario,
    get_scam_tool_declarations,
)

AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}


def test_scam_catalog_has_all_ten_categories():
    scenarios = get_scam_scenario()
    assert len(scenarios) == 10
    cats = {s["category"] for s in scenarios}
    assert {
        "guaranteed_high_returns",
        "fake_investment_app",
        "ponzi_scheme",
        "fake_financial_adviser",
        "social_media_tips",
        "suspicious_payment_request",
        "otp_upi_pin_request",
        "pressure_to_invest",
        "impersonation_of_financial_institutions",
        "unverified_investment_platforms",
    } == cats


def test_scam_analyse_defangs_links_and_blocks_secrets(client):
    resp = client.post(
        "/api/scam/analyse",
        json={
            "message_text": "Guaranteed 5% daily return! Urgent pay at https://evil.example/pay or share your OTP.",
            "channel": "whatsapp",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    res = body["data"]
    assert res["educational_risk_classification"] == "critical"
    assert res["is_definitive_fraud_claim"] is False
    assert res["links_opened"] is False
    assert len(body["components"]) == 6
    assert "https://evil.example" not in body["components"][0]["fictional_message"]
    assert "[redacted-link]" in body["components"][0]["fictional_message"]

    assert client.post("/api/scam/analyse", json={"message_text": "My UPI PIN: 9988"}).status_code == 422


def test_scam_public_keys_hidden_history_and_tools(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        sc_resp = client.get("/api/scam/scenarios")
        assert sc_resp.status_code == 200
        assert sc_resp.json()["data"]["total_scenarios"] == 10
        for s in sc_resp.json()["data"]["scenarios"]:
            assert "explanation" not in s
            for o in s["safe_options"]:
                assert "is_safe" not in o

        assert client.get("/api/scam/history").status_code == 401

        safe_resp = client.post(
            "/api/scam/decision",
            json={
                "scenario_id": "SCAM_OTP_PIN_REQUEST",
                "selected_option_id": "hang_up_verify",
                "assessment_answer": "Hang up and verify directly via your bank's official app or branch",
            },
            headers=AUTH_A,
        )
        assert safe_resp.status_code == 200
        assert safe_resp.json()["data"]["is_safe_choice"] is True
        assert safe_resp.json()["data"]["scam_awareness_score"]["awareness_score_pct"] == 100.0

        hist = client.get("/api/scam/history", headers=AUTH_A)
        assert hist.status_code == 200
        assert len(hist.json()["data"]["history"]) == 1

        score = calculate_scam_awareness_score([{"is_correct": True}, {"is_correct": False}])
        assert score["awareness_score_pct"] == 50.0

        assert evaluate_scam_decision("SCAM_PONZI", "join_early").data["is_safe_choice"] is False
        assert analyse_suspicious_message("Install our APK to recruit 5 members").data["educational_risk_classification"] == "critical"

        assert {d.name for d in get_scam_tool_declarations()} == {"analyse_suspicious_message", "evaluate_scam_decision", "get_scam_scenario"}
        tout = execute_scam_tool("get_scam_scenario", user_id=DEMO_USER_ID, arguments={})
        assert len(tout["scenarios"]) == 10
    finally:
        set_supabase_gateway(None)
