"""Unit, API, persistence, security, and Gemini tool tests for Feature 1 — Investment Fear Detection."""

import pytest
from pydantic import ValidationError
from app.ai.tool_registry import AgentToolRegistry
from app.database.repositories import ConversationRepository, ToolCallRepository
from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.schemas.fear import FearDetectRequest, FearStructuredAIOutput
from app.services.fear_detection import (
    classify_fear_category,
    detect_investment_fear,
    execute_detect_investment_fear_tool,
    generate_fear_followup,
    get_detect_investment_fear_gemini_tool,
    get_user_fear_history,
    map_fear_to_learning_activity,
)
from tests.conftest import MockGeminiClient

USER_B_ID = "99999999-0000-4000-8000-000000000099"
AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}
AUTH_B = {"Authorization": f"Bearer demo_token:{USER_B_ID}"}


def test_list_all_ten_fear_categories_endpoint(client):
    resp = client.get("/api/fear/categories")
    assert resp.status_code == 200
    body = resp.json()
    assert body["feature"] == "fear_detection"
    cats = body["calculated_results"]["categories"]
    assert body["calculated_results"]["total_categories"] == 10
    assert len(cats) == 10
    ids = {c["id"] for c in cats}
    assert ids == {
        "fear_of_losing_money",
        "lack_of_financial_knowledge",
        "trust_in_fd_gold_only",
        "fear_of_fraud",
        "insufficient_savings",
        "irregular_income",
        "fear_of_locking_money",
        "previous_negative_experience",
        "fear_of_jargon",
        "fear_of_market_volatility",
    }


def test_classify_fear_with_mocked_gemini():
    override = FearStructuredAIOutput(
        primary_fear="trust_in_fd_gold_only",
        secondary_fears=["fear_of_losing_money", "invalid_category_should_be_dropped"],
        confidence_estimate=0.82,
        supporting_explanation="User prefers FD and gold because equity feels risky.",
        financial_knowledge_gaps=["inflation"],
    )
    mock = MockGeminiClient(structured_override=override)
    result, used_live = classify_fear_category("I only trust FD and gold.", gemini_client=mock)
    assert used_live is True
    assert result.primary_fear == "trust_in_fd_gold_only"
    assert result.secondary_fears == ["fear_of_losing_money"]
    assert result.supporting_evidence  # backfilled deterministically when AI leaves empty
    assert len(mock.calls) == 1


def test_map_fear_to_learning_activity_required_mappings():
    loss_map = map_fear_to_learning_activity("fear_of_losing_money")
    assert "panic_simulator" in loss_map["relevant_simulation_ids"]
    assert "LES_RISK_RETURN" in loss_map["relevant_lesson_ids"]
    assert "Investment Panic Simulator" in loss_map["recommended_features"]

    fd_map = map_fear_to_learning_activity("trust_in_fd_gold_only")
    assert "parallel_lives" in fd_map["relevant_simulation_ids"]

    fraud_map = map_fear_to_learning_activity("fear_of_fraud", ["fear_of_locking_money"])
    assert "LES_FRAUD_PREVENTION" in fraud_map["relevant_lesson_ids"]
    assert "scam_awareness" in fraud_map["relevant_simulation_ids"]
    assert "emergency_simulator" in fraud_map["relevant_simulation_ids"]

    savings_map = map_fear_to_learning_activity("insufficient_savings")
    assert "financial_readiness" in savings_map["relevant_simulation_ids"]
    assert "emergency_simulator" in savings_map["relevant_simulation_ids"]

    irr_map = map_fear_to_learning_activity("irregular_income")
    assert "adaptive_sip" in irr_map["relevant_simulation_ids"]

    know_map = map_fear_to_learning_activity("lack_of_financial_knowledge")
    assert "Personalised Financial Education" in know_map["recommended_features"]
    assert "Adaptive Learning Journey" in know_map["recommended_features"]

    vol_map = map_fear_to_learning_activity("fear_of_market_volatility")
    assert "panic_simulator" in vol_map["relevant_simulation_ids"]


def test_hinglish_mutual_fund_example_and_chatbot_components(client):
    resp = client.post(
        "/api/fear/detect",
        json={
            "user_input": "Mujhe mutual fund mein paisa lagane se darr lagta hai.",
            "preferred_language": "hinglish",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    res = body["calculated_results"]

    assert res["primary_fear"] == "fear_of_losing_money"
    assert res["supporting_evidence"]
    assert "uncalibrated" in res["confidence_note"].lower()
    assert res["is_concern_broad_or_unclear"] is True
    assert "panic_simulator" in res["relevant_simulation_ids"]
    assert any(
        tok in res["personalised_educational_explanation"].lower()
        for tok in ("gir", "lose value", "not guaranteed", "guaranteed nahi")
    )
    assert any(
        "crash simulation" in q.lower() or "simulation" in q.lower()
        for q in res["suggested_followup_questions"]
    )

    comp_types = [c["type"] for c in res["chatbot_components"]]
    assert comp_types == [
        "fear_assessment_card",
        "identified_concern",
        "educational_explanation",
        "suggested_lesson_buttons",
        "suggested_simulation_buttons",
    ]
    assert res["chatbot_components"][3]["buttons"]
    assert res["chatbot_components"][4]["buttons"]


def test_market_volatility_category_detection():
    req = FearDetectRequest(user_input="Daily market ups and downs and volatility make me stressed.")
    res = detect_investment_fear(req)
    assert res.calculated_results["primary_fear"] == "fear_of_market_volatility"
    assert "panic_simulator" in res.calculated_results["relevant_simulation_ids"]


def test_detect_investment_fear_endpoint(client):
    resp = client.post(
        "/api/fear/detect",
        json={
            "user_input": "I am afraid of scams and losing money in fake apps",
            "onboarding_answers": {"income_type": "salaried"},
            "preferred_language": "en",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["feature"] == "fear_detection"
    assert body["is_simulation"] is True
    assert "uncalibrated" in body["calculated_results"]["confidence_note"].lower()
    assert body["calculated_results"]["primary_fear"] in {
        "fear_of_fraud",
        "fear_of_losing_money",
    }
    assert body["calculated_results"]["relevant_lesson_ids"]


def test_detect_fear_rejects_actual_otp_value(client):
    resp = client.post(
        "/api/fear/detect",
        json={"user_input": "My OTP is 482910 please help me invest"},
    )
    assert resp.status_code == 422
    assert resp.json()["error_code"] == "SENSITIVE_DATA_REJECTED"


def test_detect_investment_fear_service_direct():
    req = FearDetectRequest(user_input="My freelance income is very irregular every month.")
    res = detect_investment_fear(req)
    assert res.calculated_results["primary_fear"] == "irregular_income"


def test_multisource_context_and_non_diagnostic_sanitization():
    override = FearStructuredAIOutput(
        primary_fear="trust_in_fd_gold_only",
        secondary_fears=["insufficient_savings"],
        confidence_estimate=0.77,
        supporting_explanation=(
            "This looks like a financial phobia and an irrational fear with guaranteed high returns in equity."
        ),
        financial_knowledge_gaps=["inflation"],
    )
    mock = MockGeminiClient(structured_override=override)
    req = FearDetectRequest(
        user_input="I stick to FD and gold.",
        onboarding_answers={"income_type": "salaried", "savings_preference": "fd_gold"},
        assessment_results={"literacy_score": 40, "weak_topics": ["inflation", "diversification"]},
        financial_profile={"monthly_income": 30000, "monthly_essential_expenses": 20000, "emergency_fund": 10000},
        previous_fears=[{"primary_fear": "fear_of_losing_money"}],
    )
    res = detect_investment_fear(req, gemini_client=mock)
    exp = res.educational_explanation.lower()
    assert "phobia" not in exp
    assert "irrational" not in exp
    assert "guaranteed high returns" not in exp
    sources = set(res.calculated_results["context_sources_used"])
    assert {"user_message", "onboarding_questionnaire", "assessment_input", "financial_profile_input", "previous_fears_input"}.issubset(sources)
    assert len(res.calculated_results["supporting_evidence"]) >= 4


def test_generate_fear_followup_unclear_vs_specific():
    unclear = generate_fear_followup(
        "fear_of_losing_money",
        user_input="Mujhe mutual fund se darr lagta hai",
        preferred_language="hinglish",
    )
    assert len(unclear) >= 2
    assert "chinta" in unclear[0].lower()
    assert any("simulation" in q.lower() for q in unclear)

    specific = generate_fear_followup(
        "fear_of_fraud",
        user_input="Someone sent me a fake telegram app scam asking for OTP last week",
        preferred_language="en",
    )
    assert len(specific) >= 1
    assert any("scam" in q.lower() or "red flag" in q.lower() for q in specific)


def test_supabase_persistence_and_user_isolation(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        # Unauthenticated history request must fail with 401
        assert client.get("/api/fear/history").status_code == 401

        conv_a = ConversationRepository().create(DEMO_USER_ID, title="User A Chat", language="hinglish")

        # User A detects fear (authenticated) -> persists to investment_fears
        detect_resp = client.post(
            "/api/fear/detect",
            json={
                "user_input": "Daily market ups and downs and volatility scare me.",
                "conversation_id": conv_a["id"],
                "preferred_language": "en",
            },
            headers=AUTH_A,
        )
        assert detect_resp.status_code == 200
        dres = detect_resp.json()["calculated_results"]
        assert dres["persisted"] is True
        rec = dres["persisted_record"]
        assert rec["user_id"] == DEMO_USER_ID
        assert rec["conversation_id"] == conv_a["id"]
        assert rec["primary_fear"] == "fear_of_market_volatility"
        assert "created_at" in rec
        assert "financial_profiles" in dres["context_sources_used"]
        assert "profiles" in dres["context_sources_used"]

        # User A history contains the persisted record
        hist_a = client.get("/api/fear/history", headers=AUTH_A)
        assert hist_a.status_code == 200
        items_a = hist_a.json()["calculated_results"]["history"]
        assert any(r["id"] == rec["id"] for r in items_a)
        assert hist_a.json()["calculated_results"]["summary"]["total_records"] >= 1

        # User B sees NONE of User A's records
        hist_b = client.get("/api/fear/history", headers=AUTH_B)
        assert hist_b.status_code == 200
        assert hist_b.json()["calculated_results"]["history"] == []

        # User B CANNOT link a fear record to User A's conversation
        cross_resp = client.post(
            "/api/fear/detect",
            json={
                "user_input": "I am afraid of losing money.",
                "conversation_id": conv_a["id"],
            },
            headers=AUTH_B,
        )
        assert cross_resp.status_code in (403, 404)
    finally:
        set_supabase_gateway(None)


def test_gemini_tool_declaration_execution_and_registry():
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        tool = get_detect_investment_fear_gemini_tool()
        decls = tool.function_declarations
        assert len(decls) == 1
        assert decls[0].name == "detect_investment_fear"
        props = decls[0].parameters_json_schema["properties"]
        assert "user_input" in props
        assert "user_id" not in props  # ownership never comes from LLM args

        conv = ConversationRepository().create(DEMO_USER_ID, title="Tool Audit Test", language="hinglish")
        result = execute_detect_investment_fear_tool(
            user_id=DEMO_USER_ID,
            conversation_id=conv["id"],
            arguments={
                "user_input": "Mujhe mutual fund mein paisa lagane se darr lagta hai.",
                "preferred_language": "hinglish",
            },
        )
        assert result["calculated_results"]["primary_fear"] == "fear_of_losing_money"
        assert result["chatbot_components"]

        logs = ToolCallRepository().list_for_conversation(conv["id"])
        assert len(logs) == 1
        assert logs[0]["tool_name"] == "detect_investment_fear"
        assert logs[0]["status"] == "completed"

        # Invalid arguments rejected by Pydantic
        with pytest.raises(ValidationError):
            execute_detect_investment_fear_tool(
                user_id=DEMO_USER_ID,
                conversation_id=conv["id"],
                arguments={"user_input": "x"},
            )

        # AgentToolRegistry exposes and executes detect_investment_fear
        reg = AgentToolRegistry(user_id=DEMO_USER_ID, conversation_id=conv["id"])
        assert "detect_investment_fear" in reg.allowlist
        assert reg.get_gemini_tool_declarations()[0].name == "detect_investment_fear"
        reg_out = reg.execute(
            "detect_investment_fear",
            {"user_input": "I fear fake investment apps and scams"},
        )
        assert reg_out["calculated_results"]["primary_fear"] == "fear_of_fraud"
    finally:
        set_supabase_gateway(None)


def test_get_user_fear_history_service_direct():
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        resp = get_user_fear_history(DEMO_USER_ID)
        assert resp.feature == "fear_detection"
        assert "summary" in resp.calculated_results
        assert "history" in resp.calculated_results
    finally:
        set_supabase_gateway(None)
