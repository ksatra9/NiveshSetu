"""Unit, API, duplicate prevention, auth, and Gemini tool tests for Feature 11 — Financial Assessment."""

from app.core.data_loader import load_json_dataset
from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.services.financial_assessment import (
    calculate_literacy_score,
    calculate_topic_scores,
    execute_assessment_tool,
    get_assessment_tool_declarations,
    identify_weak_topics,
    recommend_next_lesson,
)

AUTH_A = {"Authorization": f"Bearer demo_token:{DEMO_USER_ID}"}


def test_calculate_literacy_score_topic_scores_and_weak_topics():
    q_map = {q["question_id"]: q for q in load_json_dataset("assessment_questions.json")}
    answers = {
        "Q001": {"user_answer": 7000, "is_correct": True, "topic": "income_expenses"},
        "Q004": {"user_answer": "True", "is_correct": False, "topic": "inflation"},
        "Q015": {"user_answer": 25, "is_correct": True, "topic": "risk_and_return"},
    }
    topic_scores = calculate_topic_scores(answers, q_map)
    assert topic_scores["inflation"] == 0.0
    score = calculate_literacy_score(answers, q_map)
    assert score["correct_count"] == 2
    assert score["is_suitability_assessment"] is False
    weak = identify_weak_topics(score["topic_accuracy"], threshold=70.0)
    assert weak["weak_topics"] == ["inflation"]
    assert recommend_next_lesson(weak["weak_topics"]) == "LES_INFLATION"


def test_assessment_endpoints_no_key_leak_dup_reject_and_history(client, db_session):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        assert client.get("/api/assessment/history").status_code == 401

        start_resp = client.post(
            "/api/assessment/start",
            json={"user_id": "assess_u1", "num_questions": 5, "personalise_wording": False},
            headers=AUTH_A,
        )
        assert start_resp.status_code == 200
        body = start_resp.json()
        assert len(body["components"]) == 8
        data = body["data"]
        session_id = data["session_id"]
        questions = data["questions"]
        assert set(data["question_types_included"]) == {"mcq", "scenario", "true_false", "calculation", "decision"}
        for q in questions:
            assert "correct_answer" not in q
            assert "explanation" not in q

        assert client.get(f"/api/assessment/{session_id}").status_code == 404
        assert client.get(f"/api/assessment/{session_id}", headers={"Authorization":"Bearer demo_token:other"}).status_code == 404
        sess_resp = client.get(f"/api/assessment/{session_id}", headers=AUTH_A)
        assert sess_resp.status_code == 200
        assert sess_resp.json()["data"]["next_question"]["question_id"] == questions[0]["question_id"]

        bank = {q["question_id"]: q for q in load_json_dataset("assessment_questions.json")}
        for idx, q in enumerate(questions):
            ans = "WRONG_OPTION" if idx == 0 else bank[q["question_id"]]["correct_answer"]
            a_resp = client.post("/api/assessment/answer", headers=AUTH_A, json={"session_id": session_id, "question_id": q["question_id"], "user_answer": ans})
            assert a_resp.status_code == 200
            assert a_resp.json()["data"]["is_correct"] is (idx != 0)

        # Duplicate submission MUST return 409
        dup = client.post("/api/assessment/answer", headers=AUTH_A, json={"session_id": session_id, "question_id": questions[0]["question_id"], "user_answer": "retry"})
        assert dup.status_code == 409

        res_resp = client.get(f"/api/assessment/results/{session_id}", headers=AUTH_A)
        assert res_resp.status_code == 200
        assert res_resp.json()["data"]["literacy_score"] == 80.0

        hist = client.get("/api/assessment/history", headers=AUTH_A)
        assert hist.status_code == 200
        assert hist.json()["data"]["total_sessions"] >= 1

        assert {d.name for d in get_assessment_tool_declarations()} == {"start_financial_assessment", "submit_assessment_answer", "get_assessment_results"}
        tout = execute_assessment_tool("start_financial_assessment", user_id=DEMO_USER_ID, arguments={"num_questions": 3}, db=db_session)
        assert tout["feature"] == "financial_assessment"
    finally:
        set_supabase_gateway(None)
