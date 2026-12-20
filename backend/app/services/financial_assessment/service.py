"""Feature 11 — Interactive Financial Assessment engine (reviewed answer keys + Supabase/SQLite)."""

import json
import uuid
from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.data_loader import load_json_dataset
from app.core.exceptions import InvalidInputError, ResourceNotFoundError
from app.database.repositories import AssessmentRepository
from app.database.supabase_client import ConflictError
from app.models.db_models import AssessmentSession
from app.schemas.assessment import StartAssessmentRequest
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response

ASSESSMENT_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's encouraging financial assessment educator. "
    "Strict rules: 1) Explain why an answer is correct or incorrect clearly and kindly. "
    "2) NEVER alter calculated scores or numeric answers. "
    "3) Remind learners that financial literacy scores are NOT investment suitability assessments."
)

SUITABILITY_DISCLAIMER = (
    "Financial literacy scores measure educational understanding only and are NOT investment suitability assessments."
)

_ALL_TYPES = ["mcq", "scenario", "true_false", "calculation", "decision"]


def _questions_list() -> list[dict[str, Any]]:
    return load_json_dataset("assessment_questions.json")


def _questions_map() -> dict[str, dict[str, Any]]:
    return {q["question_id"]: q for q in _questions_list()}


def _strip_answer_key(q: dict[str, Any], display_question: str | None = None) -> dict[str, Any]:
    return {
        "question_id": q["question_id"],
        "topic": q["topic"],
        "difficulty": q["difficulty"],
        "type": q["type"],
        "question": display_question or q["question"],
        "options": q["options"],
    }


def _build_assessment_components(
    *,
    current_question: dict[str, Any] | None = None,
    answered_count: int = 0,
    total_questions: int = 0,
    feedback: dict[str, Any] | None = None,
    score_info: dict[str, Any] | None = None,
    weak_info: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    topic_acc = (score_info or {}).get("topic_accuracy", {})
    rec_lesson = (weak_info or {}).get("recommended_next_lesson_id", "LES_FINANCIAL_GOALS")
    return validate_safe_components([
        {"type": "interactive_quiz_card", "question": current_question},
        {"type": "mcq_buttons", "options": (current_question or {}).get("options", [])},
        {"type": "question_progress_indicator", "answered": answered_count, "total": total_questions},
        {"type": "answer_feedback_card", "feedback": feedback},
        {
            "type": "topic_performance_chart",
            "chart_data": {"labels": list(topic_acc.keys()), "series": {"topic_accuracy_pct": list(topic_acc.values())}},
        },
        {
            "type": "literacy_score_card",
            "literacy_score": (score_info or {}).get("literacy_score", 0.0),
            "estimated_level": (score_info or {}).get("estimated_level", "beginner"),
            "disclaimer": SUITABILITY_DISCLAIMER,
        },
        {"type": "knowledge_gap_card", "weak_topics": (weak_info or {}).get("weak_topics", [])},
        {
            "type": "recommended_lesson_button",
            "lesson_id": rec_lesson,
            "label": f"Review Lesson {rec_lesson}",
            "target_endpoint": f"/api/education/lessons/{rec_lesson}",
        },
    ])


def generate_assessment(
    db: Session | None,
    request: StartAssessmentRequest,
    gemini_client: GeminiClient | None = None,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    pool = _questions_list()
    if request.difficulty:
        filtered = [q for q in pool if q["difficulty"] == request.difficulty]
        if filtered:
            pool = filtered
    if request.topics:
        topic_set = {t.lower().strip() for t in request.topics}
        filtered = [q for q in pool if q["topic"].lower() in topic_set]
        if filtered:
            pool = filtered

    selected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for qtype in _ALL_TYPES:
        for q in pool:
            if q["type"] == qtype and q["question_id"] not in seen_ids and len(selected) < request.num_questions:
                selected.append(q)
                seen_ids.add(q["question_id"])
                break
    for q in pool:
        if len(selected) >= request.num_questions:
            break
        if q["question_id"] not in seen_ids:
            selected.append(q)
            seen_ids.add(q["question_id"])

    client = gemini_client or get_gemini_client()
    public_questions: list[dict[str, Any]] = []
    for q in selected:
        wording = q["question"]
        if request.personalise_wording and q["type"] != "calculation":
            rewritten, _ = client.generate_explanation(
                f"Rephrase this question warmly in '{request.preferred_language}' WITHOUT changing "
                f"any meaning, options, or numeric facts. Return only the question text:\n{q['question']}",
                fallback_text=q["question"],
                system_instruction=ASSESSMENT_SYSTEM_INSTRUCTION,
            )
            wording = rewritten.strip() or q["question"]
        public_questions.append(_strip_answer_key(q, display_question=wording))

    if authenticated_user_id:
        sb_sess = AssessmentRepository().create_session(
            authenticated_user_id,
            {
                "conversation_id": request.conversation_id,
                "assessment_type": "adaptive_literacy",
                "difficulty": request.difficulty,
                "total_questions": len(public_questions),
            },
        )
        session_id = sb_sess["id"]
        # Store selected public questions in topic_wise_scores metadata container safely only if needed on SQLite;
        # always also persist in SQLite when db is provided so session lookup works identically.
        if db is not None:
            session = AssessmentSession(
                session_id=session_id,
                user_id=authenticated_user_id,
                difficulty=request.difficulty,
                topics_json=json.dumps(request.topics or []),
                question_ids_json=json.dumps([q["question_id"] for q in selected]),
                answers_json="{}",
                status="in_progress",
            )
            db.add(session)
            db.commit()
    else:
        assert db is not None
        session_id = f"assess_{uuid.uuid4().hex[:12]}"
        session = AssessmentSession(
            session_id=session_id,
            user_id=request.user_id or "demo_user",
            difficulty=request.difficulty,
            topics_json=json.dumps(request.topics or []),
            question_ids_json=json.dumps([q["question_id"] for q in selected]),
            answers_json="{}",
            status="in_progress",
        )
        db.add(session)
        db.commit()

    components = _build_assessment_components(
        current_question=public_questions[0] if public_questions else None,
        answered_count=0,
        total_questions=len(public_questions),
    )

    return build_response(
        feature="financial_assessment",
        input_assumptions=request.model_dump(),
        calculated_results={
            "session_id": session_id,
            "total_questions": len(public_questions),
            "question_types_included": sorted({q["type"] for q in public_questions}),
            "questions": public_questions,
            "chatbot_components": components,
        },
        educational_explanation=(
            f"Assessment started with {len(public_questions)} question(s). "
            "Submit answers one by one for explanations and topic-wise scoring."
        ),
        components=components,
        available_actions=[
            {
                "action_id": "submit_answer",
                "label": "Submit Answer",
                "description": "Evaluate an answer deterministically against the answer key.",
                "target_endpoint": "/api/assessment/answer",
                "payload_hint": {"session_id": session_id, "question_id": public_questions[0]["question_id"]},
            }
        ],
        warnings=[SUITABILITY_DISCLAIMER],
    )


def select_next_question(db: Session, session_id: str) -> dict[str, Any] | None:
    session = db.get(AssessmentSession, session_id)
    if session is None:
        raise ResourceNotFoundError(f"Assessment session '{session_id}' not found.")
    q_ids = json.loads(session.question_ids_json or "[]")
    answers = json.loads(session.answers_json or "{}")
    q_map = _questions_map()
    for qid in q_ids:
        if qid not in answers and qid in q_map:
            return _strip_answer_key(q_map[qid])
    return None


def _grade_single(q: dict[str, Any], user_answer: Any) -> bool:
    correct = q["correct_answer"]
    if q["type"] == "calculation":
        try:
            num_user = float(str(user_answer).replace(",", "").strip())
            num_correct = float(correct)
            tol = float(q.get("numeric_tolerance", 1.0))
            return abs(num_user - num_correct) <= tol
        except (TypeError, ValueError):
            return False
    return str(user_answer).strip().lower() == str(correct).strip().lower()


def require_owner(db, session_id, uid):
    session = db.get(AssessmentSession, session_id)
    if session is None or (not session_id.startswith("assess_") and session.user_id != uid):
        raise ResourceNotFoundError("Assessment not found.")
    return session


def evaluate_answer(
    db: Session,
    session_id: str,
    question_id: str,
    user_answer: Any,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    session = require_owner(db, session_id, authenticated_user_id)
    q_ids = json.loads(session.question_ids_json or "[]")
    if question_id not in q_ids:
        raise InvalidInputError(f"Question '{question_id}' does not belong to session '{session_id}'.")

    answers = json.loads(session.answers_json or "{}")
    if question_id in answers:
        raise ConflictError(f"Question '{question_id}' has already been answered in session '{session_id}'.")

    q = _questions_map().get(question_id)
    if q is None:
        raise ResourceNotFoundError(f"Question '{question_id}' not found in reviewed bank.")

    is_correct = _grade_single(q, user_answer)
    if authenticated_user_id and not session_id.startswith("assess_"):
        repo = AssessmentRepository()
        repo.save_answer_and_rescore(
            session_id=session_id, user_id=authenticated_user_id,
            question_id=str(uuid.uuid5(uuid.UUID("11111111-2222-3333-4444-555555555555"), f"question:{question_id}")),
            presented_question=_strip_answer_key(q), user_answer=user_answer, is_correct=is_correct,
            ai_feedback=q["explanation"],
        )
    answers[question_id] = {
        "user_answer": user_answer,
        "is_correct": is_correct,
        "topic": q["topic"],
        "lesson_id": q["lesson_id"],
    }
    session.answers_json = json.dumps(answers)

    if len(answers) >= len(q_ids):
        score_info = calculate_literacy_score(answers, _questions_map())
        session.literacy_score = score_info["literacy_score"]
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)

    db.commit()

    next_q = select_next_question(db, session_id)
    feedback = {
        "question_id": question_id,
        "is_correct": is_correct,
        "correct_answer": q["correct_answer"],
        "explanation": q["explanation"],
        "recommended_lesson_id": q["lesson_id"] if not is_correct else None,
        "literacy_score": session.literacy_score if session.status == "completed" else None,
    }
    components = _build_assessment_components(
        current_question=next_q,
        answered_count=len(answers),
        total_questions=len(q_ids),
        feedback=feedback,
    )

    return build_response(
        feature="financial_assessment",
        input_assumptions={"session_id": session_id, "question_id": question_id},
        calculated_results={
            **feedback,
            "session_id": session_id,
            "answered_count": len(answers),
            "total_questions": len(q_ids),
            "next_question": next_q,
            "session_status": session.status,
            "chatbot_components": components,
        },
        educational_explanation=f"{'Correct!' if is_correct else 'Not quite.'} {q['explanation']}",
        components=components,
        available_actions=[
            {
                "action_id": "view_results",
                "label": "View Results & Literacy Score",
                "description": "Retrieve topic-wise accuracy and weak-topic lesson recommendations.",
                "target_endpoint": f"/api/assessment/results/{session_id}",
            }
        ],
        warnings=[SUITABILITY_DISCLAIMER],
    )


def calculate_topic_scores(
    answers: dict[str, dict[str, Any]],
    questions_map: dict[str, dict[str, Any]],
) -> dict[str, float]:
    topic_stats: dict[str, dict[str, int]] = {}
    for qid, a in answers.items():
        topic = a.get("topic") or questions_map.get(qid, {}).get("topic", "general")
        topic_stats.setdefault(topic, {"correct": 0, "total": 0})
        topic_stats[topic]["total"] += 1
        if a["is_correct"]:
            topic_stats[topic]["correct"] += 1
    return {t: round((s["correct"] / s["total"]) * 100.0, 2) for t, s in topic_stats.items()}


def calculate_literacy_score(
    answers: dict[str, dict[str, Any]],
    questions_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if not answers:
        return {"literacy_score": 0.0, "estimated_level": "beginner", "correct_count": 0, "total_answered": 0, "topic_accuracy": {}}

    correct_total = sum(1 for a in answers.values() if a["is_correct"])
    total = len(answers)
    score = round((correct_total / total) * 100.0, 2)
    topic_accuracy = calculate_topic_scores(answers, questions_map)
    level = "advanced" if score >= 80 else ("intermediate" if score >= 50 else "beginner")
    return {
        "literacy_score": score,
        "estimated_level": level,
        "correct_count": correct_total,
        "total_answered": total,
        "topic_accuracy": topic_accuracy,
        "is_suitability_assessment": False,
    }


def identify_weak_topics(topic_accuracy: dict[str, float], threshold: float = 70.0) -> dict[str, Any]:
    lessons_by_topic = {
        l["topic"]: l["lesson_id"] for l in load_json_dataset("financial_lessons.json") if "topic" in l
    }
    weak = sorted([t for t, acc in topic_accuracy.items() if acc < threshold], key=lambda t: topic_accuracy[t])
    rec_lessons = [lessons_by_topic[t] for t in weak if t in lessons_by_topic]
    return {
        "weak_topics": weak,
        "recommended_lesson_ids": rec_lessons,
        "recommended_next_lesson_id": rec_lessons[0] if rec_lessons else "LES_FINANCIAL_GOALS",
    }


def recommend_next_lesson(weak_topics: list[str]) -> str:
    lessons_by_topic = {
        l["topic"]: l["lesson_id"] for l in load_json_dataset("financial_lessons.json") if "topic" in l
    }
    for t in weak_topics:
        if t in lessons_by_topic:
            return lessons_by_topic[t]
    return "LES_FINANCIAL_GOALS"


def get_assessment_session(db: Session, session_id: str) -> FeatureResponse:
    session = db.get(AssessmentSession, session_id)
    if session is None:
        raise ResourceNotFoundError(f"Assessment session '{session_id}' not found.")
    q_ids = json.loads(session.question_ids_json or "[]")
    answers = json.loads(session.answers_json or "{}")
    next_q = select_next_question(db, session_id)
    components = _build_assessment_components(
        current_question=next_q,
        answered_count=len(answers),
        total_questions=len(q_ids),
    )
    return build_response(
        feature="financial_assessment",
        input_assumptions={"session_id": session_id},
        calculated_results={
            "session_id": session_id,
            "status": session.status,
            "answered_count": len(answers),
            "total_questions": len(q_ids),
            "next_question": next_q,
            "chatbot_components": components,
        },
        educational_explanation=f"Assessment session is {session.status} ({len(answers)}/{len(q_ids)} answered).",
        components=components,
        warnings=[SUITABILITY_DISCLAIMER],
    )


def generate_assessment_feedback(
    db: Session,
    session_id: str,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    session = db.get(AssessmentSession, session_id)
    if session is None:
        raise ResourceNotFoundError(f"Assessment session '{session_id}' not found.")

    answers = json.loads(session.answers_json or "{}")
    q_ids = json.loads(session.question_ids_json or "[]")
    score_info = calculate_literacy_score(answers, _questions_map())
    weak_info = identify_weak_topics(score_info["topic_accuracy"])
    learning_progress_pct = round((len(answers) / max(len(q_ids), 1)) * 100.0, 2)

    fallback = (
        f"Your financial literacy score is {score_info['literacy_score']:.1f}% "
        f"({score_info['correct_count']}/{score_info['total_answered']} correct; "
        f"level: {score_info['estimated_level']}). "
        + (
            f"Topics to strengthen: {', '.join(weak_info['weak_topics'])}. "
            f"Recommended next lesson: {weak_info['recommended_next_lesson_id']}."
            if weak_info["weak_topics"]
            else "Great foundation across tested topics! Try an interactive simulator next."
        )
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"Provide encouraging coaching feedback without changing scores or treating score as investment suitability:\n"
        f"{score_info}\nWeak topics: {weak_info}",
        fallback_text=fallback,
        system_instruction=ASSESSMENT_SYSTEM_INSTRUCTION,
    )
    components = _build_assessment_components(
        answered_count=len(answers),
        total_questions=len(q_ids),
        score_info=score_info,
        weak_info=weak_info,
    )

    return build_response(
        feature="financial_assessment",
        input_assumptions={"session_id": session_id},
        calculated_results={
            "session_status": session.status,
            "learning_progress_pct": learning_progress_pct,
            **score_info,
            **weak_info,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        chart_data={
            "labels": list(score_info["topic_accuracy"].keys()),
            "series": {"topic_accuracy_pct": list(score_info["topic_accuracy"].values())},
        },
        components=components,
        available_actions=[
            {
                "action_id": "open_recommended_lesson",
                "label": f"Review Lesson {weak_info['recommended_next_lesson_id']}",
                "description": "Address your highest-priority weak topic.",
                "target_endpoint": f"/api/education/lessons/{weak_info['recommended_next_lesson_id']}",
            }
        ],
        warnings=[SUITABILITY_DISCLAIMER, *([] if used_live else ["Using deterministic coaching summary (live Gemini API not active)."])],
    )


def get_assessment_history(user_id: str, *, limit: int = 20) -> FeatureResponse:
    sessions = AssessmentRepository().list_sessions(user_id, limit=limit)
    return build_response(
        feature="financial_assessment",
        input_assumptions={"limit": limit},
        calculated_results={"history": sessions, "total_sessions": len(sessions)},
        educational_explanation=f"Retrieved {len(sessions)} assessment session(s).",
        warnings=[SUITABILITY_DISCLAIMER],
    )
