"""Unit, API, repository, consent, safety, and Gemini tool tests for Feature 2 — Personalised Financial Education."""

import pytest
from pydantic import ValidationError
from app.ai.tool_registry import AgentToolRegistry
from app.core.exceptions import ResourceNotFoundError
from app.database.repositories import ConversationRepository, EducationRepository, ToolCallRepository
from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.schemas.education import ExplainConceptRequest, PersonaliseLessonRequest
from app.services.financial_education import (
    execute_education_tool,
    explain_financial_concept,
    generate_knowledge_check,
    generate_personalised_example,
    get_education_gemini_tool,
    get_financial_lesson,
    get_financial_topics,
    get_related_simulation,
    personalise_financial_lesson,
    personalise_lesson,
)

USER_B_ID = "99999999-0000-4000-8000-000000000099"
AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}
AUTH_B = {"Authorization": f"Bearer demo_token:{USER_B_ID}"}

REQUIRED_LESSON_STRUCTURE_KEYS = {
    "lesson_title",
    "learning_objective",
    "simple_explanation",
    "real_life_analogy",
    "personalised_numerical_example",
    "financial_risks",
    "interactive_activity",
    "related_simulation",
    "knowledge_check",
    "lesson_summary",
    "suggested_next_topic",
}

REQUIRED_CHATBOT_COMPONENT_TYPES = [
    "lesson_card",
    "real_life_example_card",
    "financial_calculation_card",
    "interactive_chart",
    "knowledge_check",
    "start_simulation_button",
    "complete_lesson_button",
]


def test_get_financial_lesson_and_missing():
    lesson = get_financial_lesson("LES_INFLATION")
    assert lesson["title"] == "Inflation: The Silent Shrinking of Cash"
    assert REQUIRED_LESSON_STRUCTURE_KEYS.issubset(lesson.keys())
    assert lesson["lesson_code"] == "LES_INFLATION"
    assert lesson["is_reviewed"] is False
    assert lesson["content_version"] >= 1
    with pytest.raises(ResourceNotFoundError):
        get_financial_lesson("LES_DOES_NOT_EXIST")


def test_personalise_lesson_with_mock_gemini(mock_gemini):
    text, used_live, warnings = personalise_lesson(
        "LES_EMERGENCY_FUND",
        user_profile={"income_type": "freelancer"},
        knowledge_level="beginner",
        preferred_language="hinglish",
        gemini_client=mock_gemini,
    )
    assert used_live is True
    assert "[MockGemini]" in text
    assert isinstance(warnings, list)


def test_get_related_simulation():
    sim = get_related_simulation("LES_SIP")
    assert sim["simulation_id"] == "emergency_simulator"
    assert sim["endpoint"] == "/api/emergency/simulate"


def test_get_financial_topics_all_17():
    resp = get_financial_topics()
    assert resp.calculated_results["total_topics"] == 17
    topics = resp.calculated_results["topics"]
    assert all("lesson_code" in t and "estimated_minutes" in t and t["is_reviewed"] is False for t in topics)


def test_small_merchant_diversification_analogy_and_consent_math():
    # With consent=True and monthly_income=35000
    ex_consented = generate_personalised_example(
        "LES_DIVERSIFICATION",
        occupation="small merchant",
        monthly_income=35000,
        consent_given=True,
    )
    assert "different types of products" in ex_consented["analogy"].lower()
    assert ex_consented["used_personal_income"] is True
    assert ex_consented["assumptions"]["monthly_income_used_inr"] == 35000.0
    assert ex_consented["calculation_engine"] == "deterministic_python_decimal"
    assert ex_consented["chart_data"]["labels"]

    # Without consent -> MUST NOT apply personal income
    ex_no_consent = generate_personalised_example(
        "LES_DIVERSIFICATION",
        occupation="small merchant",
        monthly_income=35000,
        consent_given=False,
    )
    assert ex_no_consent["used_personal_income"] is False
    assert ex_no_consent["assumptions"]["monthly_income_used_inr"] == 30000.0


def test_generate_knowledge_check_graded_and_ungraded():
    ungraded = generate_knowledge_check("LES_RISK_RETURN")
    assert ungraded["options"]
    assert "evaluation" not in ungraded

    correct = generate_knowledge_check("LES_RISK_RETURN", user_answer="100%")
    assert correct["evaluation"]["is_correct"] is True

    wrong = generate_knowledge_check("LES_RISK_RETURN", user_answer="50%")
    assert wrong["evaluation"]["is_correct"] is False
    assert wrong["evaluation"]["correct_option"] == "100%"


def test_education_endpoints(client):
    topics_resp = client.get("/api/education/topics")
    assert topics_resp.status_code == 200
    assert topics_resp.json()["calculated_results"]["total_topics"] == 17

    beg_resp = client.get("/api/education/topics?difficulty=beginner")
    assert beg_resp.status_code == 200
    assert all(
        t["difficulty"] == "beginner"
        for t in beg_resp.json()["calculated_results"]["topics"]
    )

    lesson_resp = client.get("/api/education/lessons/LES_COMPOUNDING?personalise=true&preferred_language=hi")
    assert lesson_resp.status_code == 200
    lbody = lesson_resp.json()
    assert lbody["calculated_results"]["lesson"]["lesson_id"] == "LES_COMPOUNDING"
    assert "[MockGemini]" in lbody["educational_explanation"]
    assert [c["type"] for c in lbody["calculated_results"]["chatbot_components"]] == REQUIRED_CHATBOT_COMPONENT_TYPES

    missing_resp = client.get("/api/education/lessons/UNKNOWN_999")
    assert missing_resp.status_code == 404

    explain_resp = client.post(
        "/api/education/explain",
        json={
            "concept": "inflation",
            "knowledge_level": "beginner",
            "preferred_language": "en",
            "user_profile": {"income_type": "merchant"},
        },
    )
    assert explain_resp.status_code == 200
    assert explain_resp.json()["calculated_results"]["matched_lesson_id"] == "LES_INFLATION"


def test_personalise_endpoint_full_payload_and_components(client):
    resp = client.post(
        "/api/education/personalise",
        json={
            "lesson_id": "LES_DIVERSIFICATION",
            "occupation": "small merchant",
            "monthly_income": 35000,
            "monthly_expenses": 24000,
            "savings": 50000,
            "investment_experience": "never_invested",
            "knowledge_level": "beginner",
            "investment_fears": ["fear_of_losing_money"],
            "financial_goals": ["emergency savings"],
            "preferred_language": "hinglish",
            "completed_lessons": ["LES_INCOME_EXPENSES"],
            "consent_given": True,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    res = body["calculated_results"]

    assert REQUIRED_LESSON_STRUCTURE_KEYS.issubset(res["structured_lesson"].keys())
    assert "different types of products" in res["structured_lesson"]["real_life_analogy"].lower()
    assert res["numerical_example"]["used_personal_income"] is True
    assert res["is_reviewed"] is False
    assert body["chart_data"] is not None
    assert [c["type"] for c in res["chatbot_components"]] == REQUIRED_CHATBOT_COMPONENT_TYPES


def test_generated_lesson_never_marked_reviewed_and_user_context(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        repo = EducationRepository()
        saved = repo.save_generated_lesson({
            "lesson_code": "LES_GEN_TEST",
            "title": "Draft Lesson",
            "category": "diversification",
            "difficulty": "beginner",
            "content": {"simple_explanation": "Test"},
            "learning_objectives": ["Understand diversification"],
            "real_life_example": "Shopkeeper analogy",
            "related_simulation": "parallel_lives",
            "estimated_minutes": 5,
            "is_reviewed": True,  # MUST be forced to False
        })
        assert saved["is_reviewed"] is False
        assert saved["content_version"] == 1

        # Updating increments version and still enforces is_reviewed=False
        updated = repo.save_generated_lesson({
            "lesson_code": "LES_GEN_TEST",
            "title": "Draft Lesson v2",
            "category": "diversification",
            "difficulty": "beginner",
            "is_reviewed": True,
        })
        assert updated["is_reviewed"] is False
        assert updated["content_version"] == 2

        # Authenticated personalisation loads authorised user context & persists draft as unreviewed
        conv_a = ConversationRepository().create(DEMO_USER_ID, title="Edu Chat", language="hinglish")
        resp = client.post(
            "/api/education/personalise",
            json={
                "lesson_id": "LES_DIVERSIFICATION",
                "conversation_id": conv_a["id"],
                "persist_generated": True,
            },
            headers=AUTH_A,
        )
        assert resp.status_code == 200
        res = resp.json()["calculated_results"]
        assert "profiles" in res["personalisation_context"]["context_sources"]
        assert "financial_profiles" in res["personalisation_context"]["context_sources"]
        assert res["persisted_generated"]["is_reviewed"] is False

        # Cross-user conversation_id rejected
        cross = client.post(
            "/api/education/personalise",
            json={"lesson_id": "LES_DIVERSIFICATION", "conversation_id": conv_a["id"]},
            headers=AUTH_B,
        )
        assert cross.status_code in (403, 404)
    finally:
        set_supabase_gateway(None)


def test_education_safety_and_credential_rejection(client):
    resp = client.post(
        "/api/education/explain",
        json={"concept": "My OTP is 654321 explain mutual funds"},
    )
    assert resp.status_code == 422
    assert resp.json()["error_code"] == "SENSITIVE_DATA_REJECTED"


def test_no_consent_warning_when_income_supplied(mock_gemini):
    res = personalise_financial_lesson(
        PersonaliseLessonRequest(
            lesson_id="LES_BUDGETING",
            monthly_income=35000,
            consent_given=False,
        ),
        gemini_client=mock_gemini,
    )
    assert res.calculated_results["numerical_example"]["used_personal_income"] is False
    assert any("consent_given=False" in w for w in res.warnings)


def test_explain_concept_service_faq_fallback(mock_gemini):
    res = explain_financial_concept(
        ExplainConceptRequest(concept="unknown exotic derivative"),
        gemini_client=mock_gemini,
    )
    assert res.feature == "financial_education"
    assert res.educational_explanation


def test_gemini_education_tools_and_registry(mock_gemini):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        tool = get_education_gemini_tool()
        names = {d.name for d in tool.function_declarations}
        assert names == {
            "get_financial_lesson",
            "personalise_financial_lesson",
            "explain_financial_concept",
        }
        for d in tool.function_declarations:
            assert "user_id" not in d.parameters_json_schema["properties"]

        conv = ConversationRepository().create(DEMO_USER_ID, title="Edu Tool Audit", language="en")

        out1 = execute_education_tool(
            "get_financial_lesson",
            user_id=DEMO_USER_ID,
            conversation_id=conv["id"],
            arguments={"lesson_id": "LES_INFLATION"},
            gemini_client=mock_gemini,
        )
        assert out1["lesson"]["lesson_id"] == "LES_INFLATION"

        out2 = execute_education_tool(
            "personalise_financial_lesson",
            user_id=DEMO_USER_ID,
            conversation_id=conv["id"],
            arguments={
                "lesson_id": "LES_DIVERSIFICATION",
                "occupation": "small merchant",
                "monthly_income": 35000,
                "consent_given": True,
            },
            gemini_client=mock_gemini,
        )
        assert [c["type"] for c in out2["chatbot_components"]] == REQUIRED_CHATBOT_COMPONENT_TYPES

        out3 = execute_education_tool(
            "explain_financial_concept",
            user_id=DEMO_USER_ID,
            conversation_id=conv["id"],
            arguments={"concept": "compounding"},
            gemini_client=mock_gemini,
        )
        assert out3["calculated_results"]["matched_lesson_id"] == "LES_COMPOUNDING"

        logs = ToolCallRepository().list_for_conversation(conv["id"])
        assert [l["tool_name"] for l in logs] == [
            "get_financial_lesson",
            "personalise_financial_lesson",
            "explain_financial_concept",
        ]

        # Validation rejects invalid arguments
        with pytest.raises(ValidationError):
            execute_education_tool(
                "get_financial_lesson",
                user_id=DEMO_USER_ID,
                arguments={"lesson_id": "x"},
            )

        # AgentToolRegistry exposes and executes all 3 tools
        reg = AgentToolRegistry(user_id=DEMO_USER_ID, conversation_id=conv["id"])
        decl_names = {d.name for d in reg.get_gemini_tool_declarations()}
        assert names.issubset(decl_names)
        assert reg.execute("get_financial_lesson", {"lesson_id": "LES_GOLD"})["lesson"]["lesson_id"] == "LES_GOLD"
    finally:
        set_supabase_gateway(None)
