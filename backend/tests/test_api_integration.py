"""End-to-end API integration test across all 12 NiveshSetu AI modules and OpenAPI schema."""

EXPECTED_PATHS = {
    "/health",
    "/api/fear/detect",
    "/api/education/topics",
    "/api/education/lessons/{lesson_id}",
    "/api/education/explain",
    "/api/learning/path",
    "/api/learning/progress/{user_id}",
    "/api/learning/complete",
    "/api/learning/next/{user_id}",
    "/api/emergency/scenarios",
    "/api/emergency/simulate",
    "/api/emergency/compare",
    "/api/panic/simulate",
    "/api/panic/decision",
    "/api/parallel/compare",
    "/api/life/start",
    "/api/life/state/{session_id}",
    "/api/life/decision",
    "/api/life/report/{session_id}",
    "/api/scam/scenarios",
    "/api/scam/analyse",
    "/api/scam/decision",
    "/api/goals/simulate",
    "/api/goals/compare",
    "/api/insights/analyse",
    "/api/insights/summary/{user_id}",
    "/api/assessment/start",
    "/api/assessment/answer",
    "/api/assessment/results/{session_id}",
    "/api/language/detect",
    "/api/language/translate",
    "/api/language/transcribe",
    "/api/language/speak",
}

COMMON_ENVELOPE_KEYS = {
    "feature",
    "status",
    "input_assumptions",
    "calculated_results",
    "educational_explanation",
    "chart_data",
    "available_actions",
    "warnings",
    "is_simulation",
    "simulation_disclaimer",
}


def _assert_envelope(resp, expected_feature: str, *, expect_simulation: bool = True):
    assert resp.status_code == 200, f"Unexpected {resp.status_code}: {resp.text}"
    body = resp.json()
    assert COMMON_ENVELOPE_KEYS.issubset(body.keys())
    assert body["feature"] == expected_feature
    assert body["status"] == "success"
    assert body["is_simulation"] is expect_simulation
    assert body["simulation"] is expect_simulation
    return body


def test_openapi_schema_contains_all_endpoints(client):
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = set(schema.json()["paths"].keys())
    missing = EXPECTED_PATHS - paths
    assert not missing, f"Missing API paths: {missing}"


def test_full_end_to_end_user_journey(client):
    user_id = "e2e_aarav"

    # 1. Detect Fear
    fear = _assert_envelope(
        client.post(
            "/api/fear/detect",
            json={"user_input": "I only trust FD and gold because I fear losing money"},
        ),
        "fear_detection",
    )
    primary_fear = fear["calculated_results"]["primary_fear"]

    # 2. Build Adaptive Learning Path
    path = _assert_envelope(
        client.post(
            "/api/learning/path",
            json={
                "user_id": user_id,
                "knowledge_level": "beginner",
                "investment_fears": [primary_fear],
                "financial_goals": ["emergency savings"],
            },
        ),
        "adaptive_learning",
    )
    first_lesson_id = path["calculated_results"]["learning_path"][0]["lesson_id"]

    # 3. Fetch & Personalise Lesson
    _assert_envelope(
        client.get(f"/api/education/lessons/{first_lesson_id}?personalise=true"),
        "financial_education",
    )

    # 4. Complete Lesson
    _assert_envelope(
        client.post(
            "/api/learning/complete",
            json={"user_id": user_id, "lesson_id": first_lesson_id, "score": 92},
        ),
        "adaptive_learning",
    )

    # 5. Simulate Emergency
    _assert_envelope(
        client.post(
            "/api/emergency/simulate",
            json={
                "monthly_income": 45000,
                "essential_expenses": 22000,
                "discretionary_expenses": 6000,
                "emi": 4500,
                "emergency_savings": 50000,
                "monthly_sip": 5000,
                "emergency_type": "job_loss",
                "emergency_duration_months": 3,
            },
        ),
        "emergency_simulator",
    )

    # 6. Simulate Panic Crash & Decision
    _assert_envelope(
        client.post(
            "/api/panic/decision",
            json={"portfolio_initial_value": 100000, "crash_percentage": 20, "decision": "continue_holding"},
        ),
        "panic_simulator",
    )

    # 7. Parallel Financial Lives
    _assert_envelope(
        client.post(
            "/api/parallel/compare",
            json={"initial_savings": 50000, "monthly_contribution": 5000, "duration_years": 5},
        ),
        "parallel_lives",
    )

    # 8. Life Decision Simulator
    life = _assert_envelope(client.post("/api/life/start", json={"user_id": user_id}), "life_decision")
    sid = life["calculated_results"]["state"]["session_id"]
    first_opt = life["calculated_results"]["current_scenario"]["options"][0]["id"]
    _assert_envelope(client.post("/api/life/decision", json={"session_id": sid, "option_id": first_opt}), "life_decision")
    _assert_envelope(client.get(f"/api/life/report/{sid}"), "life_decision")

    # 9. Scam Awareness
    _assert_envelope(
        client.post("/api/scam/analyse", json={"message_text": "Guaranteed 50% monthly return via VIP APK"}),
        "scam_awareness",
    )

    # 10. Goal Planning
    goal = _assert_envelope(
        client.post(
            "/api/goals/simulate",
            json={
                "goal_type": "emergency_savings",
                "target_amount": 180000,
                "existing_savings": 40000,
                "target_duration_years": 2,
                "monthly_contribution": 5000,
            },
        ),
        "goal_planning",
    )

    # 11. Financial Insights (synthetic persona with explicit consent)
    _assert_envelope(
        client.post(
            "/api/insights/analyse",
            json={
                "user_id": user_id,
                "consent_given": True,
                "data_source": "synthetic",
                "use_demo_persona_id": "salaried_starter",
            },
        ),
        "financial_insights",
    )
    _assert_envelope(client.get(f"/api/insights/summary/{user_id}"), "financial_insights")

    # 12. Assessment
    assess = _assert_envelope(
        client.post("/api/assessment/start", json={"user_id": user_id, "num_questions": 5}),
        "financial_assessment",
    )
    aid = assess["calculated_results"]["session_id"]
    _assert_envelope(client.get(f"/api/assessment/results/{aid}"), "financial_assessment")

    # 13. Multilingual Companion (non-simulation utility endpoint)
    _assert_envelope(
        client.post(
            "/api/language/translate",
            json={"text": goal["educational_explanation"], "target_language": "hi"},
        ),
        "multilingual",
        expect_simulation=False,
    )
