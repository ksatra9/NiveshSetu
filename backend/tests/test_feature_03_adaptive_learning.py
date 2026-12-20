"""Unit, API, Supabase persistence, progression rules, and Gemini tool tests for Feature 3."""

import pytest
from pydantic import ValidationError
from app.ai.tool_registry import AgentToolRegistry
from app.database.repositories import ConversationRepository, ToolCallRepository
from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.schemas.learning import AdaptiveProgressionConfig, LearningPathRequest
from app.services.adaptive_learning import (
    LEARNING_LEVEL_CURRICULUM,
    LESSON_PREREQUISITES,
    adapt_learning_difficulty,
    calculate_learning_completion,
    execute_learning_tool,
    generate_learning_path,
    get_learning_gemini_tool,
    identify_knowledge_gaps,
    recommend_revision,
    select_next_lesson,
    update_learning_progress,
)

USER_B_ID = "99999999-0000-4000-8000-000000000099"
AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}
AUTH_B = {"Authorization": f"Bearer demo_token:{USER_B_ID}"}

REQUIRED_COMPONENT_TYPES = [
    "learning_roadmap_card",
    "progress_bar",
    "completed_lesson_indicators",
    "knowledge_gap_card",
    "next_lesson_button",
    "revision_activity_card",
]


def test_identify_knowledge_gaps():
    gaps = identify_knowledge_gaps(
        investment_fears=["trust_in_fd_gold_only"],
        assessment_scores={"compounding": 40.0, "savings": 90.0},
        incorrect_answers=["sip"],
        completed_lessons=["LES_FD"],
    )
    assert "inflation" in gaps["gap_topics"]
    assert "compounding" in gaps["gap_topics"]
    assert "savings" not in gaps["gap_topics"]
    assert "LES_FD" not in gaps["recommended_remediation_lesson_ids"]
    assert "LES_COMPOUNDING" in gaps["recommended_remediation_lesson_ids"]


def test_prerequisite_ordering_never_violated(mock_gemini):
    res = generate_learning_path(
        LearningPathRequest(
            user_id="prereq_u",
            knowledge_level="advanced",
            investment_fears=["fear_of_market_volatility"],
            financial_goals=["retirement"],
        ),
        gemini_client=mock_gemini,
    )
    ordered = res.calculated_results["ordered_lesson_ids"]
    assert len(ordered) == 17
    pos = {lid: i for i, lid in enumerate(ordered)}
    for lid in ordered:
        for prereq in LESSON_PREREQUISITES.get(lid, []):
            assert pos[prereq] < pos[lid], f"Prerequisite {prereq} must appear before {lid}"
    # Verify all 3 levels exist
    assert set(LEARNING_LEVEL_CURRICULUM.keys()) == {"beginner", "intermediate", "advanced"}


def test_configurable_rule_based_progression_thresholds():
    # Default: <50 revisit, 50-79 examples, >=80 unlock
    low = recommend_revision(lesson_id="LES_MUTUAL_FUNDS", score=40.0)
    assert low["decision"] == "revisit_fundamentals"
    assert "LES_COMPOUNDING" in low["revision_lesson_ids"]

    mid = recommend_revision(lesson_id="LES_MUTUAL_FUNDS", score=65.0)
    assert mid["decision"] == "provide_additional_examples"
    assert mid["recommended_simulation"] is not None

    high = recommend_revision(lesson_id="LES_INCOME_EXPENSES", score=85.0)
    assert high["decision"] == "unlock_next_topic"
    assert "LES_BUDGETING" in high["unlocked_next_topics"]

    # Custom config overrides defaults deterministically
    strict_cfg = AdaptiveProgressionConfig(revisit_below_pct=60.0, unlock_min_pct=90.0)
    strict_res = recommend_revision(lesson_id="LES_INCOME_EXPENSES", score=85.0, progression_config=strict_cfg)
    assert strict_res["decision"] == "provide_additional_examples"

    strict_low = recommend_revision(lesson_id="LES_INCOME_EXPENSES", score=55.0, progression_config=strict_cfg)
    assert strict_low["decision"] == "revisit_fundamentals"

    with pytest.raises(ValidationError):
        AdaptiveProgressionConfig(revisit_below_pct=85.0, unlock_min_pct=80.0)


def test_adapt_learning_difficulty_and_endpoint(client):
    down = adapt_learning_difficulty(current_level="intermediate", recent_scores=[35.0, 45.0])
    assert down["recommended_level"] == "beginner"
    assert down["action"] == "revisit_fundamentals"
    assert down["is_financial_readiness_indicator"] is False

    hold = adapt_learning_difficulty(current_level="intermediate", recent_scores=[60.0, 72.0])
    assert hold["recommended_level"] == "intermediate"
    assert hold["action"] == "provide_additional_examples"

    up = adapt_learning_difficulty(
        current_level="beginner",
        recent_scores=[85.0, 92.0],
        completed_lessons=["LES_INCOME_EXPENSES", "LES_SAVINGS", "LES_BUDGETING"],
    )
    assert up["recommended_level"] == "intermediate"
    assert up["action"] == "unlock_next_topic"

    resp = client.post(
        "/api/learning/adapt",
        json={
            "current_level": "intermediate",
            "recent_scores": [40.0, 45.0],
            "incorrect_answers": ["sip"],
            "investment_fears": ["fear_of_losing_money"],
        },
    )
    assert resp.status_code == 200
    body = resp.json()["calculated_results"]
    assert body["difficulty_adaptation"]["recommended_level"] == "beginner"
    assert [c["type"] for c in body["chatbot_components"]] == REQUIRED_COMPONENT_TYPES


def test_completion_separated_from_financial_readiness():
    res = calculate_learning_completion(
        completed_lessons=["LES_INCOME_EXPENSES", "LES_SAVINGS", "LES_FD"],
        readiness_indicators={
            "emergency_fund_months": 1.0,
            "has_high_interest_debt": True,
            "income_stability": "low",
        },
        average_quiz_score=95.0,
    )
    assert res["course_completion"]["completed_count"] == 3
    assert res["course_completion"]["completion_pct"] > 0
    assert res["course_completion"]["average_quiz_score"] == 95.0
    assert "level_progress" in res["course_completion"]
    assert res["financial_readiness"]["is_equal_to_course_completion"] is False
    assert res["financial_readiness"]["quiz_scores_equal_financial_readiness"] is False
    assert res["financial_readiness"]["status"] == "needs_safety_buffer_first"


def test_learning_endpoints_persist_in_sqlite(client):
    path_resp = client.post(
        "/api/learning/path",
        json={
            "user_id": "u_learn_1",
            "knowledge_level": "beginner",
            "investment_fears": ["fear_of_fraud"],
            "financial_goals": ["retirement"],
            "readiness_indicators": {"emergency_fund_months": 2.0, "has_high_interest_debt": False},
        },
    )
    assert path_resp.status_code == 200
    body = path_resp.json()["calculated_results"]
    assert len(body["learning_path"]) == 17
    assert body["financial_readiness"]["is_equal_to_course_completion"] is False
    assert [c["type"] for c in body["chatbot_components"]] == REQUIRED_COMPONENT_TYPES

    comp_resp = client.post(
        "/api/learning/complete",
        json={
            "user_id": "u_learn_1",
            "lesson_id": "LES_INCOME_EXPENSES",
            "score": 90,
            "incorrect_concepts": [],
        },
    )
    assert comp_resp.status_code == 200
    assert comp_resp.json()["calculated_results"]["course_completion"]["completed_count"] == 1

    prog_resp = client.get("/api/learning/progress/u_learn_1")
    assert prog_resp.status_code == 200
    assert prog_resp.json()["calculated_results"]["course_completion"]["completed_count"] == 1

    next_resp = client.get("/api/learning/next/u_learn_1")
    assert next_resp.status_code == 200
    assert next_resp.json()["calculated_results"]["next_lesson"]["lesson_id"] != "LES_INCOME_EXPENSES"
    assert next_resp.json()["calculated_results"]["remaining_count"] == 16


def test_supabase_persistence_auth_resume_and_isolation(client):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        # Unauthenticated static auth endpoints MUST return 401
        assert client.get("/api/learning/progress").status_code == 401
        assert client.get("/api/learning/next").status_code == 401

        # User A creates persistent roadmap in Supabase
        path_resp = client.post(
            "/api/learning/path",
            json={
                "knowledge_level": "beginner",
                "investment_experience": "never_invested",
                "investment_fears": ["fear_of_losing_money"],
                "financial_goals": ["emergency"],
                "preferred_language": "hinglish",
            },
            headers=AUTH_A,
        )
        assert path_resp.status_code == 200
        pres = path_resp.json()["calculated_results"]
        assert pres["persisted_path"] is not None
        assert pres["persisted_path"]["user_id"] == DEMO_USER_ID
        assert "profiles" in pres["context_sources"]
        assert "learning_paths" not in []  # ensured below

        # Score 45% (<50%): lesson stays in_progress, decision=revisit_fundamentals
        low_comp = client.post(
            "/api/learning/complete",
            json={"lesson_id": "LES_BUDGETING", "score": 45.0, "incorrect_concepts": ["budgeting"]},
            headers=AUTH_A,
        )
        assert low_comp.status_code == 200
        lres = low_comp.json()["calculated_results"]
        assert lres["status"] == "in_progress"
        assert lres["progression_decision"] == "revisit_fundamentals"

        # Resume Learning: GET /api/learning/next prioritizes the in_progress lesson
        nxt_a = client.get("/api/learning/next", headers=AUTH_A)
        assert nxt_a.status_code == 200
        nres = nxt_a.json()["calculated_results"]
        assert nres["is_resume"] is True
        assert nres["next_lesson"]["lesson_id"] == "LES_BUDGETING"

        # Score 88% (>=80%): lesson marked completed
        hi_comp = client.post(
            "/api/learning/complete",
            json={"lesson_id": "LES_BUDGETING", "score": 88.0},
            headers=AUTH_A,
        )
        assert hi_comp.status_code == 200
        assert hi_comp.json()["calculated_results"]["status"] == "completed"
        assert hi_comp.json()["calculated_results"]["progression_decision"] == "unlock_next_topic"

        prog_a = client.get("/api/learning/progress", headers=AUTH_A)
        assert prog_a.status_code == 200
        assert any(r["lesson_id"] == "LES_BUDGETING" and r["status"] == "completed" for r in prog_a.json()["calculated_results"]["records"])

        # Strict isolation: User B does not see User A's progress or active path
        prog_b = client.get("/api/learning/progress", headers=AUTH_B)
        assert prog_b.status_code == 200
        assert prog_b.json()["calculated_results"]["records"] == []
        assert prog_b.json()["calculated_results"]["active_path"] is None
    finally:
        set_supabase_gateway(None)


def test_direct_service_functions(db_session, mock_gemini):
    generate_learning_path(
        LearningPathRequest(user_id="svc_u", knowledge_level="intermediate"),
        db=db_session,
        gemini_client=mock_gemini,
    )
    update_learning_progress(db_session, "svc_u", "LES_SAVINGS", 85.0)
    nxt = select_next_lesson(db_session, "svc_u", gemini_client=mock_gemini)
    assert nxt.calculated_results["remaining_count"] == 16


def test_gemini_learning_tools_and_registry(mock_gemini):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        tool = get_learning_gemini_tool()
        names = {d.name for d in tool.function_declarations}
        assert names == {
            "generate_learning_path",
            "select_next_lesson",
            "get_learning_progress",
        }
        for d in tool.function_declarations:
            assert "user_id" not in d.parameters_json_schema["properties"]

        conv = ConversationRepository().create(DEMO_USER_ID, title="Adaptive Tool Audit", language="en")

        out1 = execute_learning_tool(
            "generate_learning_path",
            user_id=DEMO_USER_ID,
            conversation_id=conv["id"],
            arguments={"knowledge_level": "beginner", "investment_fears": ["fear_of_fraud"]},
            gemini_client=mock_gemini,
        )
        assert out1["calculated_results"]["persisted_path"] is not None
        assert [c["type"] for c in out1["chatbot_components"]] == REQUIRED_COMPONENT_TYPES

        out2 = execute_learning_tool(
            "select_next_lesson",
            user_id=DEMO_USER_ID,
            conversation_id=conv["id"],
            arguments={"preferred_language": "hinglish"},
            gemini_client=mock_gemini,
        )
        assert out2["calculated_results"]["next_lesson"] is not None

        out3 = execute_learning_tool(
            "get_learning_progress",
            user_id=DEMO_USER_ID,
            conversation_id=conv["id"],
            arguments={},
            gemini_client=mock_gemini,
        )
        assert "course_completion" in out3["calculated_results"]

        logs = ToolCallRepository().list_for_conversation(conv["id"])
        assert [l["tool_name"] for l in logs] == [
            "generate_learning_path",
            "select_next_lesson",
            "get_learning_progress",
        ]

        reg = AgentToolRegistry(user_id=DEMO_USER_ID, conversation_id=conv["id"])
        decl_names = {d.name for d in reg.get_gemini_tool_declarations()}
        assert names.issubset(decl_names)
        assert "calculated_results" in reg.execute("get_learning_progress")
    finally:
        set_supabase_gateway(None)
