"""Feature 3 — Independent Adaptive Learning Journey engine.

Creates personalised, prerequisite-aware learning roadmaps across Beginner,
Intermediate, and Advanced tracks using configurable rule-based progression
thresholds (<50% revisit fundamentals, 50%–79% additional examples, >=80% unlock).

Core invariants:
- Pure Python determines ALL progression, prerequisites, gaps, and difficulty changes.
- Gemini explains WHY a lesson is useful for the learner — never decides progression.
- Quiz scores and course completion are NEVER equated with real-world financial readiness.
- Persists to Supabase PostgreSQL (`learning_paths`, `learning_progress`, etc.) when
  authenticated, and preserves SQLite support for offline legacy tests.
"""

import json
from datetime import datetime, timezone
from typing import Any
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.ai.gemini_client import GeminiClient, get_gemini_client
from app.core.data_loader import load_json_dataset
from app.core.safety_rules import STANDARD_DISCLAIMERS, sanitize_educational_text
from app.database.repositories import (
    AssessmentRepository,
    FearRepository,
    FinancialProfileRepository,
    GoalRepository,
    LearningRepository,
    ProfileRepository,
)
from app.database.repositories.fear_repository import db_to_canonical_fear
from app.models.db_models import LearningProgress, UserProfile
from app.schemas.chat import validate_safe_components
from app.schemas.common import FeatureResponse, build_response
from app.schemas.learning import (
    AdaptiveProgressionConfig,
    AdaptLearningRequest,
    LearningPathRequest,
)
from app.services.financial_education.service import get_financial_lesson, get_related_simulation

_LEVEL_ORDER = {"beginner": 0, "intermediate": 1, "advanced": 2}
_LEVEL_NAMES = ["beginner", "intermediate", "advanced"]

LEARNING_LEVEL_CURRICULUM: dict[str, list[str]] = {
    "beginner": [
        "LES_INCOME_EXPENSES",
        "LES_SAVINGS",
        "LES_BUDGETING",
        "LES_INFLATION",
        "LES_EMERGENCY_FUND",
        "LES_COMPOUNDING",
    ],
    "intermediate": [
        "LES_FD",
        "LES_GOLD",
        "LES_MUTUAL_FUNDS",
        "LES_SIP",
        "LES_RISK_RETURN",
        "LES_STOCK_BASICS",
        "LES_LIQUIDITY",
    ],
    "advanced": [
        "LES_DIVERSIFICATION",
        "LES_FINANCIAL_GOALS",
        "LES_PSYCHOLOGY",
        "LES_FRAUD_PREVENTION",
    ],
}

LESSON_PREREQUISITES: dict[str, list[str]] = {
    "LES_INCOME_EXPENSES": [],
    "LES_SAVINGS": [],
    "LES_BUDGETING": ["LES_INCOME_EXPENSES"],
    "LES_INFLATION": ["LES_SAVINGS"],
    "LES_EMERGENCY_FUND": ["LES_SAVINGS", "LES_BUDGETING"],
    "LES_COMPOUNDING": ["LES_INFLATION"],
    "LES_FD": ["LES_EMERGENCY_FUND", "LES_INFLATION"],
    "LES_GOLD": ["LES_INFLATION"],
    "LES_MUTUAL_FUNDS": ["LES_COMPOUNDING", "LES_FD"],
    "LES_SIP": ["LES_MUTUAL_FUNDS", "LES_EMERGENCY_FUND"],
    "LES_RISK_RETURN": ["LES_MUTUAL_FUNDS"],
    "LES_STOCK_BASICS": ["LES_RISK_RETURN"],
    "LES_LIQUIDITY": ["LES_EMERGENCY_FUND", "LES_FD"],
    "LES_DIVERSIFICATION": ["LES_RISK_RETURN", "LES_FD", "LES_GOLD"],
    "LES_FINANCIAL_GOALS": ["LES_INFLATION", "LES_COMPOUNDING", "LES_SIP"],
    "LES_PSYCHOLOGY": ["LES_RISK_RETURN", "LES_DIVERSIFICATION"],
    "LES_FRAUD_PREVENTION": [],  # Immediately accessible for fraud-safety learners
}

_FOUNDATIONAL_IDS = [
    "LES_INCOME_EXPENSES",
    "LES_SAVINGS",
    "LES_BUDGETING",
    "LES_EMERGENCY_FUND",
    "LES_FRAUD_PREVENTION",
]

_GOAL_TOPIC_MAP = {
    "emergency": ["LES_EMERGENCY_FUND", "LES_LIQUIDITY"],
    "retirement": ["LES_COMPOUNDING", "LES_INFLATION", "LES_FINANCIAL_GOALS"],
    "house": ["LES_FINANCIAL_GOALS", "LES_FD", "LES_DIVERSIFICATION"],
    "education": ["LES_INFLATION", "LES_FINANCIAL_GOALS", "LES_SIP"],
    "vehicle": ["LES_BUDGETING", "LES_LIQUIDITY", "LES_FINANCIAL_GOALS"],
    "business": ["LES_BUDGETING", "LES_EMERGENCY_FUND", "LES_RISK_RETURN"],
    "marriage": ["LES_SAVINGS", "LES_GOLD", "LES_FINANCIAL_GOALS"],
}

ADAPTIVE_SYSTEM_INSTRUCTION = (
    "You are NiveshSetu AI's encouraging learning guide. "
    "Explain concisely WHY a recommended lesson or roadmap is useful for this learner. "
    "Strict rules: "
    "1) NEVER alter or override the Python-determined lesson order, scores, or progression decisions. "
    "2) NEVER equate quiz scores or lesson completion with real-world financial readiness. "
    "3) NEVER recommend specific securities or promise guaranteed returns."
)


def _all_lessons() -> list[dict[str, Any]]:
    return load_json_dataset("financial_lessons.json")


def _lessons_by_id() -> dict[str, dict[str, Any]]:
    return {l["lesson_id"]: l for l in _all_lessons()}


def _lesson_track(lesson_id: str) -> str:
    for level, ids in LEARNING_LEVEL_CURRICULUM.items():
        if lesson_id in ids:
            return level
    return _lessons_by_id().get(lesson_id, {}).get("difficulty", "beginner")


def _fear_map() -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in load_json_dataset("fear_categories.json")}


def _topic_to_lesson_id() -> dict[str, str]:
    return {l["topic"]: l["lesson_id"] for l in _all_lessons() if "topic" in l}


def _cfg(config: AdaptiveProgressionConfig | None) -> AdaptiveProgressionConfig:
    return config or AdaptiveProgressionConfig()


def _enforce_prerequisite_order(candidate_ids: list[str], completed: set[str]) -> list[str]:
    """Ensure every lesson appears strictly AFTER its unmet prerequisites."""
    lessons_valid = _lessons_by_id()
    ordered: list[str] = []
    seen: set[str] = set()
    visiting: set[str] = set()

    def visit(lid: str) -> None:
        if lid not in lessons_valid or lid in completed or lid in seen or lid in visiting:
            return
        visiting.add(lid)
        for prereq in LESSON_PREREQUISITES.get(lid, []):
            if prereq not in completed:
                visit(prereq)
        visiting.discard(lid)
        seen.add(lid)
        ordered.append(lid)

    for cid in candidate_ids:
        visit(cid)
    return ordered


def _dependents_of(lesson_id: str) -> list[str]:
    return [lid for lid, prereqs in LESSON_PREREQUISITES.items() if lesson_id in prereqs]


def identify_knowledge_gaps(
    investment_fears: list[str] | None = None,
    assessment_scores: dict[str, float] | None = None,
    incorrect_answers: list[str] | None = None,
    completed_lessons: list[str] | None = None,
    *,
    gap_threshold_pct: float = 70.0,
) -> dict[str, Any]:
    """Deterministically detect prioritised knowledge gaps and remediation lessons."""
    fears = _fear_map()
    topic_map = _topic_to_lesson_id()
    lesson_ids_valid = {l["lesson_id"] for l in _all_lessons()}
    completed = set(completed_lessons or [])

    gap_reasons: dict[str, list[str]] = {}
    remediation_lessons: list[str] = []

    def add_gap(topic: str, reason: str, lesson_id: str | None = None) -> None:
        gap_reasons.setdefault(topic, [])
        if reason not in gap_reasons[topic]:
            gap_reasons[topic].append(reason)
        lid = lesson_id or topic_map.get(topic)
        if lid and lid in lesson_ids_valid and lid not in completed and lid not in remediation_lessons:
            remediation_lessons.append(lid)

    for fear_id in investment_fears or []:
        canon = db_to_canonical_fear(fear_id)
        meta = fears.get(canon)
        if meta:
            for topic in meta.get("knowledge_gaps", []):
                add_gap(topic, f"fear:{canon}")
            for lid in meta.get("lesson_ids", []):
                if lid not in completed and lid not in remediation_lessons:
                    remediation_lessons.append(lid)

    for topic, score in (assessment_scores or {}).items():
        if float(score) < gap_threshold_pct:
            add_gap(topic, f"low_assessment_score:{score}")

    for item in incorrect_answers or []:
        if item in lesson_ids_valid:
            if item not in completed and item not in remediation_lessons:
                remediation_lessons.append(item)
            gap_reasons.setdefault(item, [])
            if "incorrect_answer" not in gap_reasons[item]:
                gap_reasons[item].append("incorrect_answer")
        else:
            add_gap(item, "incorrect_answer")

    return {
        "gap_topics": list(gap_reasons.keys()),
        "gap_details": gap_reasons,
        "gap_threshold_pct": gap_threshold_pct,
        "recommended_remediation_lesson_ids": remediation_lessons,
    }


def calculate_learning_completion(
    completed_lessons: list[str],
    total_lessons: int | None = None,
    readiness_indicators: dict[str, Any] | None = None,
    *,
    in_progress_lessons: list[str] | None = None,
    average_quiz_score: float | None = None,
) -> dict[str, Any]:
    """Compute a complete Learning Completion Report SEPARATELY from financial readiness."""
    lessons_map = _lessons_by_id()
    all_valid = set(lessons_map.keys())
    valid_completed = sorted(set(completed_lessons) & all_valid)
    completed_set = set(valid_completed)
    in_prog = sorted((set(in_progress_lessons or []) & all_valid) - completed_set)
    total = total_lessons if total_lessons is not None else len(all_valid)
    pct = round((len(valid_completed) / total) * 100.0, 2) if total > 0 else 0.0

    level_progress: dict[str, dict[str, Any]] = {}
    for level, lids in LEARNING_LEVEL_CURRICULUM.items():
        done = [lid for lid in lids if lid in completed_set]
        level_progress[level] = {
            "completed": len(done),
            "total": len(lids),
            "completion_pct": round((len(done) / len(lids)) * 100.0, 2) if lids else 0.0,
            "completed_lesson_ids": done,
        }

    # Financial readiness is evaluated strictly on real-life indicators, NOT quiz scores or lesson count.
    indicators = readiness_indicators or {}
    ef_months = (
        float(indicators["emergency_fund_months"])
        if indicators.get("emergency_fund_months") is not None
        else None
    )
    has_high_debt = indicators.get("has_high_interest_debt")
    income_stability = indicators.get("income_stability")

    readiness_flags: list[str] = []
    if ef_months is None:
        readiness_status = "unassessed"
        readiness_flags.append("Emergency fund coverage has not been provided yet.")
    else:
        if ef_months < 3:
            readiness_flags.append("Emergency fund below 3 months of essential expenses.")
        if has_high_debt is True:
            readiness_flags.append("High-interest debt needs attention before aggressive investing.")
        if income_stability == "low":
            readiness_flags.append("Irregular/low income stability requires a larger cash buffer (6–9 months).")

        if ef_months >= 6 and not has_high_debt and income_stability != "low":
            readiness_status = "foundation_strong"
        elif ef_months >= 3 and not has_high_debt:
            readiness_status = "building_foundation"
        else:
            readiness_status = "needs_safety_buffer_first"

    return {
        "course_completion": {
            "completed_count": len(valid_completed),
            "in_progress_count": len(in_prog),
            "total_lessons": total,
            "completion_pct": pct,
            "completed_lesson_ids": valid_completed,
            "in_progress_lesson_ids": in_prog,
            "level_progress": level_progress,
            "average_quiz_score": round(average_quiz_score, 2) if average_quiz_score is not None else None,
        },
        "financial_readiness": {
            "status": readiness_status,
            "is_equal_to_course_completion": False,
            "quiz_scores_equal_financial_readiness": False,
            "emergency_fund_months": ef_months,
            "has_high_interest_debt": has_high_debt,
            "income_stability": income_stability,
            "readiness_notes": readiness_flags or ["Foundation indicators appear balanced; review periodically."],
            "reminder": STANDARD_DISCLAIMERS["completion_vs_readiness"],
        },
    }


def recommend_revision(
    *,
    lesson_id: str | None = None,
    score: float | None = None,
    incorrect_answers: list[str] | None = None,
    knowledge_gaps: list[str] | None = None,
    completed_lessons: list[str] | None = None,
    progression_config: AdaptiveProgressionConfig | None = None,
) -> dict[str, Any]:
    """Rule-based revision recommendation driven by configurable educational thresholds."""
    cfg = _cfg(progression_config)
    lessons_map = _lessons_by_id()
    completed = set(completed_lessons or [])
    revision_ids: list[str] = []
    topic_map = _topic_to_lesson_id()

    if score is not None:
        if score < cfg.revisit_below_pct:
            decision = "revisit_fundamentals"
            if lesson_id:
                for prereq in LESSON_PREREQUISITES.get(lesson_id, []):
                    if prereq not in revision_ids:
                        revision_ids.append(prereq)
                if lesson_id not in revision_ids:
                    revision_ids.append(lesson_id)
            activity_prompt = (
                f"Score ({score:.1f}%) is below the configurable {cfg.revisit_below_pct:.0f}% threshold. "
                "Revisit the prerequisite fundamentals calmly before retrying."
            )
        elif score < cfg.unlock_min_pct:
            decision = "provide_additional_examples"
            if lesson_id:
                revision_ids.append(lesson_id)
            activity_prompt = (
                f"Score ({score:.1f}%) is in the {cfg.revisit_below_pct:.0f}%–{cfg.unlock_min_pct - 1:.0f}% band. "
                "Review additional occupation-tailored examples and try the related virtual simulation."
            )
        else:
            decision = "unlock_next_topic"
            activity_prompt = (
                f"Score ({score:.1f}%) meets or exceeds the configurable {cfg.unlock_min_pct:.0f}% mastery threshold. "
                "Next eligible topics in your roadmap are unlocked!"
            )
    else:
        decision = "reinforce_gaps" if (incorrect_answers or knowledge_gaps) else "continue_roadmap"
        activity_prompt = (
            "Practice your flagged weak concepts using plain-language examples and interactive simulations."
            if (incorrect_answers or knowledge_gaps)
            else "Continue steadily through your roadmap at your own pace."
        )

    for item in (incorrect_answers or []):
        lid = item if item in lessons_map else topic_map.get(item)
        if lid and lid in lessons_map and lid not in revision_ids:
            revision_ids.append(lid)

    for gap in (knowledge_gaps or []):
        lid = gap if gap in lessons_map else topic_map.get(gap)
        if lid and lid in lessons_map and lid not in completed and lid not in revision_ids:
            revision_ids.append(lid)

    revision_lessons = [
        {
            "lesson_id": lid,
            "title": lessons_map[lid]["title"],
            "track": _lesson_track(lid),
            "target_endpoint": f"/api/education/lessons/{lid}",
        }
        for lid in revision_ids[:4]
        if lid in lessons_map
    ]

    anchor_lesson = lesson_id or (revision_ids[0] if revision_ids else "LES_INCOME_EXPENSES")
    recommended_sim = (
        get_related_simulation(anchor_lesson)
        if anchor_lesson in lessons_map
        else None
    )

    unlocked_next: list[str] = []
    if decision == "unlock_next_topic" and lesson_id:
        effective_done = completed | {lesson_id}
        for dep in _dependents_of(lesson_id):
            if dep not in effective_done and all(p in effective_done for p in LESSON_PREREQUISITES.get(dep, [])):
                unlocked_next.append(dep)

    return {
        "decision": decision,
        "activity_prompt": activity_prompt,
        "threshold_assumptions": {
            "revisit_below_pct": cfg.revisit_below_pct,
            "unlock_min_pct": cfg.unlock_min_pct,
            "note": "Configurable educational design assumptions; NOT measures of real financial readiness.",
        },
        "revision_lesson_ids": revision_ids[:4],
        "revision_lessons": revision_lessons,
        "recommended_simulation": recommended_sim,
        "unlocked_next_topics": unlocked_next,
    }


def adapt_learning_difficulty(
    *,
    current_level: str = "beginner",
    recent_scores: list[float] | None = None,
    assessment_scores: dict[str, float] | None = None,
    completed_lessons: list[str] | None = None,
    investment_fears: list[str] | None = None,
    incorrect_answers: list[str] | None = None,
    progression_config: AdaptiveProgressionConfig | None = None,
) -> dict[str, Any]:
    """Rule-based adaptive difficulty adjuster driven strictly by configurable Python thresholds."""
    cfg = _cfg(progression_config)
    cur = current_level if current_level in _LEVEL_ORDER else "beginner"
    cur_idx = _LEVEL_ORDER[cur]

    all_scores = [float(s) for s in (recent_scores or [])] + [float(s) for s in (assessment_scores or {}).values()]
    avg_score = round(sum(all_scores) / len(all_scores), 2) if all_scores else None
    completed = set(completed_lessons or [])

    if avg_score is None:
        new_level = cur
        action = "hold_current_level"
        reason = "No quiz scores available yet; keeping current level until performance data is recorded."
    elif avg_score < cfg.level_downgrade_below_avg_pct:
        new_idx = max(0, cur_idx - 1)
        new_level = _LEVEL_NAMES[new_idx]
        action = "revisit_fundamentals"
        reason = (
            f"Average score ({avg_score:.1f}%) is below {cfg.level_downgrade_below_avg_pct:.0f}%. "
            f"Recommending '{new_level}' fundamentals and prerequisite review."
        )
    elif avg_score < cfg.level_upgrade_min_avg_pct:
        new_level = cur
        action = "provide_additional_examples"
        reason = (
            f"Average score ({avg_score:.1f}%) is between {cfg.level_downgrade_below_avg_pct:.0f}% and "
            f"{cfg.level_upgrade_min_avg_pct - 1:.0f}%. Keeping '{cur}' level with extra examples and simulations."
        )
    else:
        level_lessons = LEARNING_LEVEL_CURRICULUM.get(cur, [])
        done_in_level = sum(1 for lid in level_lessons if lid in completed)
        can_promote = cur_idx < len(_LEVEL_NAMES) - 1 and (done_in_level >= max(1, len(level_lessons) // 2) or avg_score >= cfg.unlock_min_pct)
        if can_promote:
            new_level = _LEVEL_NAMES[cur_idx + 1]
            action = "unlock_next_topic"
            reason = (
                f"Average score ({avg_score:.1f}%) meets the {cfg.level_upgrade_min_avg_pct:.0f}% threshold. "
                f"Unlocking '{new_level}' topics while keeping prerequisite order enforced."
            )
        else:
            new_level = cur
            action = "unlock_next_topic"
            reason = (
                f"Average score ({avg_score:.1f}%) meets the {cfg.level_upgrade_min_avg_pct:.0f}% threshold. "
                "Unlocking the next topics in your current level."
            )

    gaps = identify_knowledge_gaps(
        investment_fears=investment_fears,
        assessment_scores=assessment_scores,
        incorrect_answers=incorrect_answers,
        completed_lessons=list(completed),
        gap_threshold_pct=cfg.gap_threshold_pct,
    )
    revision = recommend_revision(
        score=avg_score,
        incorrect_answers=incorrect_answers,
        knowledge_gaps=gaps["gap_topics"],
        completed_lessons=list(completed),
        progression_config=cfg,
    )
    return {
        "previous_level": cur,
        "recommended_level": new_level,
        "level_changed": new_level != cur,
        "action": action,
        "average_score": avg_score,
        "reason": reason,
        "thresholds_used": cfg.model_dump(),
        "revision_recommendation": revision,
        "is_financial_readiness_indicator": False,
        "disclaimer": STANDARD_DISCLAIMERS["completion_vs_readiness"],
    }


def _build_chatbot_components(
    *,
    path_items: list[dict[str, Any]],
    completion_bundle: dict[str, Any],
    gaps: dict[str, Any],
    revision: dict[str, Any],
    next_lesson: dict[str, Any] | None,
    is_resume: bool = False,
) -> list[dict[str, Any]]:
    """Build all 6 required XSS-safe structured chatbot UI components."""
    cc = completion_bundle["course_completion"]
    fr = completion_bundle["financial_readiness"]
    lessons_map = _lessons_by_id()

    indicators = [
        {
            "lesson_id": lid,
            "title": lessons_map[lid]["title"] if lid in lessons_map else lid,
            "status": "completed",
            "track": _lesson_track(lid),
        }
        for lid in cc["completed_lesson_ids"]
    ]
    for lid in cc.get("in_progress_lesson_ids", []):
        indicators.append({
            "lesson_id": lid,
            "title": lessons_map[lid]["title"] if lid in lessons_map else lid,
            "status": "in_progress",
            "track": _lesson_track(lid),
        })

    components = [
        {
            "type": "learning_roadmap_card",
            "title": "Personalised Learning Roadmap",
            "total_steps": len(path_items),
            "level_progress": cc["level_progress"],
            "steps": path_items[:8],
            "readiness_note": fr["reminder"],
        },
        {
            "type": "progress_bar",
            "title": "Learning Progress",
            "completed_count": cc["completed_count"],
            "total_lessons": cc["total_lessons"],
            "completion_pct": cc["completion_pct"],
            "average_quiz_score": cc["average_quiz_score"],
            "financial_readiness_status": fr["status"],
        },
        {
            "type": "completed_lesson_indicators",
            "title": "Lesson Progress Indicators",
            "completed_count": cc["completed_count"],
            "indicators": indicators,
        },
        {
            "type": "knowledge_gap_card",
            "title": "Identified Knowledge Gaps",
            "gap_topics": gaps.get("gap_topics", []),
            "gap_details": gaps.get("gap_details", {}),
            "recommended_remediation_lesson_ids": gaps.get("recommended_remediation_lesson_ids", []),
        },
        {
            "type": "next_lesson_button",
            "label": (
                f"{'Resume' if is_resume else 'Start'}: {next_lesson['title']}"
                if next_lesson
                else "All Starter Lessons Completed — Try a Simulator"
            ),
            "lesson_id": next_lesson["lesson_id"] if next_lesson else None,
            "is_resume": is_resume,
            "target_endpoint": (
                f"/api/education/lessons/{next_lesson['lesson_id']}"
                if next_lesson
                else "/api/parallel/compare"
            ),
            "reason": next_lesson.get("reason", "") if next_lesson else "",
        },
        {
            "type": "revision_activity_card",
            "title": "Revision & Practice Activity",
            "decision": revision["decision"],
            "activity_prompt": revision["activity_prompt"],
            "revision_lessons": revision["revision_lessons"],
            "recommended_simulation": revision["recommended_simulation"],
        },
    ]
    return validate_safe_components(components)


# --- Legacy SQLite helpers (for unauthenticated unit tests) ---

def _get_or_create_profile(db: Session, user_id: str) -> UserProfile:
    profile = db.get(UserProfile, user_id)
    if profile is None:
        profile = UserProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    return profile


def _completed_from_db(db: Session, user_id: str) -> list[str]:
    rows = db.scalars(
        select(LearningProgress).where(
            LearningProgress.user_id == user_id,
            LearningProgress.status == "completed",
        )
    ).all()
    return [r.lesson_id for r in rows]


def _load_supabase_learning_context(user_id: str) -> dict[str, Any]:
    """Load authorised learning inputs from existing Supabase tables."""
    learn_repo = LearningRepository()
    completed: set[str] = set()
    in_progress: set[str] = set()
    scores_list: list[float] = []
    incorrect: list[str] = []
    fears: list[str] = []
    goals: list[str] = []
    assessment_scores: dict[str, float] = {}
    readiness: dict[str, Any] | None = None
    sources: list[str] = []

    profile = ProfileRepository().get_by_id(user_id)
    level = None
    experience = None
    language = None
    if profile:
        level = profile.get("investment_experience") if profile.get("investment_experience") in _LEVEL_ORDER else None
        experience = profile.get("investment_experience")
        language = profile.get("preferred_language")
        sources.append("profiles")

    active_path = learn_repo.get_active_path(user_id)
    if active_path:
        level = active_path.get("knowledge_level") or level
        sources.append("learning_paths")

    prog_rows = learn_repo.list_progress(user_id)
    if prog_rows:
        sources.append("learning_progress")
        for r in prog_rows:
            code = learn_repo.resolve_lesson_code(str(r.get("lesson_id", "")))
            if r.get("status") == "completed":
                completed.add(code)
            elif r.get("status") == "in_progress":
                in_progress.add(code)
            if r.get("assessment_score") is not None:
                scores_list.append(float(r["assessment_score"]))
            for g in r.get("knowledge_gaps") or []:
                if g not in incorrect:
                    incorrect.append(str(g))

    fear_rows = FearRepository().list_for_user(user_id, limit=5)
    if fear_rows:
        sources.append("investment_fears")
        for f in fear_rows:
            if f.get("primary_fear"):
                fears.append(db_to_canonical_fear(str(f["primary_fear"])))

    assess_repo = AssessmentRepository()
    sessions = assess_repo.list_sessions(user_id, limit=3)
    if sessions:
        sources.append("assessment_sessions")
        for topic, sc in (sessions[0].get("topic_wise_scores") or {}).items():
            assessment_scores[str(topic)] = float(sc)
        for g in sessions[0].get("knowledge_gaps") or []:
            if g not in incorrect:
                incorrect.append(str(g))

    bad_answers = assess_repo.list_incorrect_answers_for_user(user_id, limit=15)
    if bad_answers:
        sources.append("assessment_answers")
        for ans in bad_answers:
            pq = ans.get("presented_question") or {}
            topic = pq.get("topic")
            if topic and topic not in incorrect:
                incorrect.append(str(topic))

    if profile and profile.get("financial_data_consent"):
        fp = FinancialProfileRepository().get_by_user(user_id)
        if fp:
            essentials = float(fp.get("monthly_essential_expenses") or 0) + float(fp.get("monthly_emi") or 0)
            ef = float(fp.get("emergency_fund") or 0)
            ef_months = round(ef / essentials, 2) if essentials > 0 else 0.0
            debt = float(fp.get("total_debt") or 0)
            inc_type = str(fp.get("income_type") or "salaried").lower()
            readiness = {
                "emergency_fund_months": ef_months,
                "has_high_interest_debt": debt > essentials * 3 if essentials > 0 else False,
                "income_stability": "low" if inc_type in ("freelance", "gig", "business", "irregular") else "steady",
            }
            sources.append("financial_profiles")

    goal_rows = GoalRepository().list_for_user(user_id)
    for g in goal_rows:
        goals.append(str(g.get("goal_type") or g.get("goal_name") or ""))

    return {
        "knowledge_level": level,
        "investment_experience": experience,
        "preferred_language": language,
        "active_path": active_path,
        "progress_rows": prog_rows,
        "completed_lessons": sorted(completed),
        "in_progress_lessons": sorted(in_progress),
        "scores_list": scores_list,
        "incorrect_answers": incorrect,
        "investment_fears": list(dict.fromkeys(fears)),
        "assessment_scores": assessment_scores,
        "financial_goals": [g for g in goals if g],
        "readiness_indicators": readiness,
        "sources": sources,
    }


def _build_sequenced_path_items(
    *,
    knowledge_level: str,
    completed: set[str],
    gaps: dict[str, Any],
    financial_goals: list[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    lessons_by_id = _lessons_by_id()
    candidate_ids: list[str] = []
    reasons: dict[str, str] = {}

    def push(lid: str, reason: str) -> None:
        if lid in lessons_by_id and lid not in completed:
            if lid not in candidate_ids:
                candidate_ids.append(lid)
                reasons[lid] = reason

    # Rule 1: Safety & fear-mitigation foundations
    for lid in _FOUNDATIONAL_IDS:
        push(lid, "Foundational financial safety lesson")

    # Rule 2: Knowledge gaps & assessment remediation
    for lid in gaps["recommended_remediation_lesson_ids"]:
        push(lid, "Addresses detected investment fear or assessment gap")

    # Rule 3: Goal-aligned lessons
    for goal in financial_goals:
        g_low = goal.lower()
        for key, lids in _GOAL_TOPIC_MAP.items():
            if key in g_low:
                for lid in lids:
                    push(lid, f"Supports financial goal: {goal}")

    # Rule 4: Remaining curriculum ordered by track proximity to target knowledge level
    target_rank = _LEVEL_ORDER.get(knowledge_level, 0)
    remaining = sorted(
        _all_lessons(),
        key=lambda l: (
            abs(_LEVEL_ORDER.get(_lesson_track(l["lesson_id"]), 0) - target_rank),
            _LEVEL_ORDER.get(_lesson_track(l["lesson_id"]), 0),
        ),
    )
    for lesson in remaining:
        push(lesson["lesson_id"], f"Core curriculum ({_lesson_track(lesson['lesson_id'])})")

    ordered_ids = _enforce_prerequisite_order(candidate_ids, completed)
    path_items: list[dict[str, Any]] = []
    for idx, lid in enumerate(ordered_ids):
        prereqs = LESSON_PREREQUISITES.get(lid, [])
        unmet = [p for p in prereqs if p not in completed]
        path_items.append({
            "step": idx + 1,
            "lesson_id": lid,
            "title": lessons_by_id[lid]["title"],
            "difficulty": lessons_by_id[lid]["difficulty"],
            "track": _lesson_track(lid),
            "prerequisites": prereqs,
            "prerequisites_met": len(unmet) == 0,
            "reason": reasons.get(lid, f"Prerequisite required before dependent lessons"),
            "related_simulation": lessons_by_id[lid]["related_simulation"],
        })
    return path_items, ordered_ids


def generate_learning_path(
    request: LearningPathRequest,
    db: Session | None = None,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    """Build a prerequisite-aware, rule-based learning path; persist to Supabase/SQLite; explain via Gemini."""
    cfg = _cfg(request.progression_config)
    completed = set(request.completed_lessons)
    in_progress: set[str] = set()
    fears = list(request.investment_fears)
    goals = list(request.financial_goals)
    assessment_scores = dict(request.assessment_scores)
    incorrect = list(request.incorrect_answers)
    readiness = request.readiness_indicators
    knowledge_level = request.knowledge_level
    preferred_language = request.preferred_language
    scores_list: list[float] = list(assessment_scores.values())
    context_sources: list[str] = ["request"]

    if authenticated_user_id and request.include_user_context:
        ctx = _load_supabase_learning_context(authenticated_user_id)
        context_sources.extend(ctx["sources"])
        completed.update(ctx["completed_lessons"])
        in_progress.update(ctx["in_progress_lessons"])
        fears = list(dict.fromkeys([*fears, *ctx["investment_fears"]]))
        goals = list(dict.fromkeys([*goals, *ctx["financial_goals"]]))
        for k, v in ctx["assessment_scores"].items():
            assessment_scores.setdefault(k, v)
        incorrect = list(dict.fromkeys([*incorrect, *ctx["incorrect_answers"]]))
        scores_list.extend(ctx["scores_list"])
        readiness = readiness or ctx["readiness_indicators"]
        if preferred_language == "en" and ctx["preferred_language"]:
            preferred_language = ctx["preferred_language"]

    if db is not None and not authenticated_user_id and request.user_id:
        profile = _get_or_create_profile(db, request.user_id)
        profile.knowledge_level = knowledge_level
        profile.detected_fears_json = json.dumps(fears)
        profile.goals_json = json.dumps(goals)
        completed.update(_completed_from_db(db, request.user_id))
        db.commit()

    gaps = identify_knowledge_gaps(
        investment_fears=fears,
        assessment_scores=assessment_scores,
        incorrect_answers=incorrect,
        completed_lessons=list(completed),
        gap_threshold_pct=cfg.gap_threshold_pct,
    )
    path_items, ordered_ids = _build_sequenced_path_items(
        knowledge_level=knowledge_level,
        completed=completed,
        gaps=gaps,
        financial_goals=goals,
    )

    avg_score = round(sum(scores_list) / len(scores_list), 2) if scores_list else None
    completion_bundle = calculate_learning_completion(
        list(completed),
        readiness_indicators=readiness,
        in_progress_lessons=list(in_progress),
        average_quiz_score=avg_score,
    )
    difficulty_plan = adapt_learning_difficulty(
        current_level=knowledge_level,
        recent_scores=scores_list,
        assessment_scores=assessment_scores,
        completed_lessons=list(completed),
        investment_fears=fears,
        incorrect_answers=incorrect,
        progression_config=cfg,
    )
    revision = difficulty_plan["revision_recommendation"]

    persisted_path: dict[str, Any] | None = None
    if authenticated_user_id:
        path_title = request.path_title or f"{knowledge_level.capitalize()} First-Time Investor Roadmap"
        objectives = [
            f"Build foundations across {len(ordered_ids)} sequenced lesson(s)",
            "Address identified knowledge gaps and investment fears",
            "Practice concepts inside risk-free virtual simulations",
        ]
        persisted_path = LearningRepository().create_path(
            authenticated_user_id,
            {
                "path_title": path_title,
                "knowledge_level": knowledge_level,
                "ordered_lesson_ids": ordered_ids,
                "current_lesson_id": ordered_ids[0] if ordered_ids else None,
                "learning_objectives": objectives,
                "status": "active" if ordered_ids else "completed",
            },
        )

    next_item = path_items[0] if path_items else None
    client = gemini_client or get_gemini_client()
    fallback = (
        f"Your personalised {knowledge_level} roadmap prioritises safety foundations, "
        f"fear remediation ({len(gaps['recommended_remediation_lesson_ids'])} gap lessons), "
        f"and {len(path_items)} prerequisite-ordered lessons. Remember: course completion builds knowledge "
        "and is separate from real-world financial readiness."
    )
    prompt = (
        f"Explain warmly in language '{preferred_language}' why this adaptive learning roadmap and "
        f"starting lesson are useful for a {knowledge_level} learner (experience={request.investment_experience}).\n"
        f"Fears: {fears}\nGoals: {goals}\n"
        f"Top 3 next lessons (determined by Python rules): {[p['title'] for p in path_items[:3]]}\n"
        f"Course completion %: {completion_bundle['course_completion']['completion_pct']}\n"
        f"Financial readiness status: {completion_bundle['financial_readiness']['status']}\n"
        "Clearly state that finishing lessons or scoring well on quizzes does NOT equal financial readiness."
    )
    explanation, used_live = client.generate_explanation(
        prompt,
        fallback_text=fallback,
        system_instruction=ADAPTIVE_SYSTEM_INSTRUCTION,
    )
    explanation, safety_warns = sanitize_educational_text(explanation)
    warnings = [STANDARD_DISCLAIMERS["completion_vs_readiness"], *safety_warns]
    if not used_live:
        warnings.append("Generated explanation using demo fallback (live Gemini API not active).")

    components = _build_chatbot_components(
        path_items=path_items,
        completion_bundle=completion_bundle,
        gaps=gaps,
        revision=revision,
        next_lesson=next_item,
        is_resume=False,
    )

    actions = []
    if next_item:
        actions.append({
            "action_id": "start_next_lesson",
            "label": f"Start: {next_item['title']}",
            "description": next_item["reason"],
            "target_endpoint": f"/api/education/lessons/{next_item['lesson_id']}",
        })
    if revision.get("recommended_simulation"):
        sim = revision["recommended_simulation"]
        actions.append({
            "action_id": "open_simulation",
            "label": sim.get("button_label", f"Try {sim['name']}"),
            "description": sim["description"],
            "target_endpoint": sim["endpoint"],
        })

    return build_response(
        feature="adaptive_learning",
        input_assumptions={
            "user_id": authenticated_user_id or request.user_id,
            "knowledge_level": knowledge_level,
            "investment_experience": request.investment_experience,
            "investment_fears": fears,
            "financial_goals": goals,
            "preferred_language": preferred_language,
            "progression_thresholds": cfg.model_dump(),
        },
        calculated_results={
            "learning_path": path_items,
            "ordered_lesson_ids": ordered_ids,
            "knowledge_gaps": gaps,
            "difficulty_adaptation": difficulty_plan,
            "revision_recommendation": revision,
            "course_completion": completion_bundle["course_completion"],
            "financial_readiness": completion_bundle["financial_readiness"],
            "learning_completion_report": completion_bundle,
            "persisted_path": persisted_path,
            "context_sources": list(dict.fromkeys(context_sources)),
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        available_actions=actions,
        warnings=warnings,
    )


def update_learning_progress(
    db: Session | None,
    user_id: str,
    lesson_id: str,
    score: float,
    incorrect_concepts: list[str] | None = None,
    *,
    authenticated_user_id: str | None = None,
    progression_config: AdaptiveProgressionConfig | None = None,
    preferred_language: str = "en",
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    """Apply configurable progression rules, persist progress to Supabase/SQLite, and recommend revision."""
    lesson = get_financial_lesson(lesson_id)
    cfg = _cfg(progression_config)
    effective_user = authenticated_user_id or user_id
    is_mastered = float(score) >= cfg.unlock_min_pct
    new_status = "completed" if is_mastered else "in_progress"
    completion_pct = 100 if is_mastered else int(round(max(0.0, min(99.0, float(score)))))
    now = datetime.now(timezone.utc)

    completed_ids: list[str] = []
    in_progress_ids: list[str] = []
    recorded_score = float(score)
    attempts = 1
    persisted_row: dict[str, Any] | None = None
    all_scores: list[float] = [float(score)]

    if authenticated_user_id:
        learn_repo = LearningRepository()
        active_path = learn_repo.get_active_path(authenticated_user_id)
        if active_path is None:
            _, default_order = _build_sequenced_path_items(
                knowledge_level="beginner",
                completed=set(),
                gaps={"recommended_remediation_lesson_ids": []},
                financial_goals=[],
            )
            active_path = learn_repo.create_path(
                authenticated_user_id,
                {
                    "path_title": "Beginner First-Time Investor Roadmap",
                    "knowledge_level": "beginner",
                    "ordered_lesson_ids": default_order,
                    "current_lesson_id": lesson_id,
                    "learning_objectives": ["Build financial foundations safely"],
                    "status": "active",
                },
            )
        persisted_row = learn_repo.upsert_progress(
            user_id=authenticated_user_id,
            learning_path_id=active_path["id"],
            lesson_id=lesson_id,
            status=new_status,
            completion_percentage=completion_pct,
            assessment_score=score,
            knowledge_gaps=incorrect_concepts or [],
        )
        attempts = int(persisted_row.get("attempt_count", 1))
        recorded_score = float(persisted_row.get("assessment_score", score))

        rows = learn_repo.list_progress(authenticated_user_id)
        all_scores = [float(r["assessment_score"]) for r in rows if r.get("assessment_score") is not None]
        for r in rows:
            code = learn_repo.resolve_lesson_code(str(r.get("lesson_id", "")))
            if r.get("status") == "completed":
                completed_ids.append(code)
            elif r.get("status") == "in_progress":
                in_progress_ids.append(code)

        # Update active path pointer deterministically
        ordered_codes = [learn_repo.resolve_lesson_code(str(uid)) for uid in (active_path.get("ordered_lesson_ids") or [])]
        next_code = next((c for c in ordered_codes if c not in completed_ids), None)
        learn_repo.update_path(
            active_path["id"],
            authenticated_user_id,
            {
                "current_lesson_id": next_code or lesson_id,
                "status": "completed" if not next_code and len(completed_ids) >= len(_all_lessons()) else "active",
            },
        )
    elif db is not None:
        _get_or_create_profile(db, effective_user)
        row = db.scalar(
            select(LearningProgress).where(
                LearningProgress.user_id == effective_user,
                LearningProgress.lesson_id == lesson_id,
            )
        )
        if row is None:
            row = LearningProgress(
                user_id=effective_user,
                lesson_id=lesson_id,
                status=new_status,
                score=score,
                attempts=1,
                incorrect_concepts_json=json.dumps(incorrect_concepts or []),
                completed_at=now if is_mastered else None,
            )
            db.add(row)
        else:
            row.status = "completed" if (row.status == "completed" or is_mastered) else "in_progress"
            row.score = max(row.score, score)
            row.attempts += 1
            row.incorrect_concepts_json = json.dumps(incorrect_concepts or [])
            if is_mastered:
                row.completed_at = now
        db.commit()
        attempts = row.attempts
        recorded_score = row.score
        all_rows = db.scalars(select(LearningProgress).where(LearningProgress.user_id == effective_user)).all()
        all_scores = [float(r.score) for r in all_rows]
        completed_ids = [r.lesson_id for r in all_rows if r.status == "completed"]
        in_progress_ids = [r.lesson_id for r in all_rows if r.status == "in_progress"]
    else:
        if is_mastered:
            completed_ids = [lesson_id]
        else:
            in_progress_ids = [lesson_id]

    avg_score = round(sum(all_scores) / len(all_scores), 2) if all_scores else None
    revision = recommend_revision(
        lesson_id=lesson_id,
        score=score,
        incorrect_answers=incorrect_concepts,
        completed_lessons=completed_ids,
        progression_config=cfg,
    )
    completion_bundle = calculate_learning_completion(
        completed_ids,
        in_progress_lessons=in_progress_ids,
        average_quiz_score=avg_score,
    )
    gaps = identify_knowledge_gaps(
        incorrect_answers=incorrect_concepts,
        completed_lessons=completed_ids,
        gap_threshold_pct=cfg.gap_threshold_pct,
    )
    path_items, _ = _build_sequenced_path_items(
        knowledge_level=_lesson_track(lesson_id),
        completed=set(completed_ids),
        gaps=gaps,
        financial_goals=[],
    )
    next_lesson = path_items[0] if path_items else None
    components = _build_chatbot_components(
        path_items=path_items,
        completion_bundle=completion_bundle,
        gaps=gaps,
        revision=revision,
        next_lesson=next_lesson,
        is_resume=not is_mastered,
    )

    fallback = (
        f"Recorded '{lesson['title']}' as {new_status} (score: {recorded_score:.1f}%, "
        f"decision: {revision['decision']}). {revision['activity_prompt']} "
        f"Course progress is now {completion_bundle['course_completion']['completion_pct']:.1f}%."
    )
    explanation = fallback
    if gemini_client is not None:
        explanation, _ = gemini_client.generate_explanation(
            f"Encourage the learner warmly in '{preferred_language}' without changing scores:\n{fallback}",
            fallback_text=fallback,
            system_instruction=ADAPTIVE_SYSTEM_INSTRUCTION,
        )

    return build_response(
        feature="adaptive_learning",
        input_assumptions={
            "user_id": effective_user,
            "lesson_id": lesson_id,
            "score": score,
            "progression_thresholds": cfg.model_dump(),
        },
        calculated_results={
            "updated_lesson_id": lesson_id,
            "lesson_title": lesson["title"],
            "status": new_status,
            "completion_percentage": completion_pct,
            "recorded_score": recorded_score,
            "attempts": attempts,
            "progression_decision": revision["decision"],
            "revision_recommendation": revision,
            "next_lesson": next_lesson,
            "persisted_progress": persisted_row,
            "course_completion": completion_bundle["course_completion"],
            "financial_readiness": completion_bundle["financial_readiness"],
            "chatbot_components": components,
        },
        educational_explanation=explanation,
        available_actions=[
            {
                "action_id": "next_lesson",
                "label": "Get Next Recommended Lesson",
                "description": "Retrieve the next rule-based lesson from your saved progress.",
                "target_endpoint": "/api/learning/next" if authenticated_user_id else f"/api/learning/next/{effective_user}",
            }
        ],
        warnings=[STANDARD_DISCLAIMERS["completion_vs_readiness"]],
    )


def get_learning_progress(
    db: Session | None,
    user_id: str,
    *,
    authenticated_user_id: str | None = None,
) -> FeatureResponse:
    """Fetch stored learning progress & completion report from Supabase (authenticated) or SQLite."""
    effective_user = authenticated_user_id or user_id
    records: list[dict[str, Any]] = []
    completed_ids: list[str] = []
    in_progress_ids: list[str] = []
    scores_list: list[float] = []
    active_path: dict[str, Any] | None = None
    fears: list[str] = []
    incorrect: list[str] = []
    readiness: dict[str, Any] | None = None
    knowledge_level = "beginner"

    if authenticated_user_id:
        ctx = _load_supabase_learning_context(authenticated_user_id)
        learn_repo = LearningRepository()
        active_path = ctx["active_path"]
        knowledge_level = ctx["knowledge_level"] or "beginner"
        fears = ctx["investment_fears"]
        incorrect = ctx["incorrect_answers"]
        readiness = ctx["readiness_indicators"]
        completed_ids = ctx["completed_lessons"]
        in_progress_ids = ctx["in_progress_lessons"]
        scores_list = ctx["scores_list"]
        for r in ctx["progress_rows"]:
            code = learn_repo.resolve_lesson_code(str(r.get("lesson_id", "")))
            records.append({
                "lesson_id": code,
                "status": r.get("status"),
                "completion_percentage": int(r.get("completion_percentage", 0)),
                "score": float(r["assessment_score"]) if r.get("assessment_score") is not None else None,
                "attempts": int(r.get("attempt_count", 0)),
                "knowledge_gaps": list(r.get("knowledge_gaps") or []),
                "completed_at": r.get("completed_at"),
            })
    elif db is not None:
        rows = db.scalars(select(LearningProgress).where(LearningProgress.user_id == effective_user)).all()
        for r in rows:
            if r.status == "completed":
                completed_ids.append(r.lesson_id)
            elif r.status == "in_progress":
                in_progress_ids.append(r.lesson_id)
            scores_list.append(float(r.score))
            ic = json.loads(r.incorrect_concepts_json or "[]")
            incorrect.extend(ic)
            records.append({
                "lesson_id": r.lesson_id,
                "status": r.status,
                "completion_percentage": 100 if r.status == "completed" else int(round(r.score)),
                "score": r.score,
                "attempts": r.attempts,
                "incorrect_concepts": ic,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            })

    avg_score = round(sum(scores_list) / len(scores_list), 2) if scores_list else None
    completion_bundle = calculate_learning_completion(
        completed_ids,
        readiness_indicators=readiness,
        in_progress_lessons=in_progress_ids,
        average_quiz_score=avg_score,
    )
    gaps = identify_knowledge_gaps(
        investment_fears=fears,
        incorrect_answers=incorrect,
        completed_lessons=completed_ids,
    )
    revision = recommend_revision(
        incorrect_answers=incorrect,
        knowledge_gaps=gaps["gap_topics"],
        completed_lessons=completed_ids,
    )
    path_items, _ = _build_sequenced_path_items(
        knowledge_level=knowledge_level,
        completed=set(completed_ids),
        gaps=gaps,
        financial_goals=[],
    )
    next_lesson = None
    is_resume = False
    if in_progress_ids:
        resume_id = in_progress_ids[0]
        next_lesson = next((p for p in path_items if p["lesson_id"] == resume_id), None)
        is_resume = next_lesson is not None
    if next_lesson is None and path_items:
        next_lesson = path_items[0]

    components = _build_chatbot_components(
        path_items=path_items,
        completion_bundle=completion_bundle,
        gaps=gaps,
        revision=revision,
        next_lesson=next_lesson,
        is_resume=is_resume,
    )

    return build_response(
        feature="adaptive_learning",
        input_assumptions={"user_id": effective_user},
        calculated_results={
            "records": records,
            "active_path": active_path,
            "resume_lesson": next_lesson if is_resume else None,
            "course_completion": completion_bundle["course_completion"],
            "financial_readiness": completion_bundle["financial_readiness"],
            "learning_completion_report": completion_bundle,
            "knowledge_gaps": gaps,
            "revision_recommendation": revision,
            "chatbot_components": components,
        },
        educational_explanation=(
            f"Found {len(records)} recorded lesson(s) for user '{effective_user}'. "
            "Course completion tracks learning activity only and does not replace emergency savings checks."
        ),
        warnings=[STANDARD_DISCLAIMERS["completion_vs_readiness"]],
    )


def select_next_lesson(
    db: Session | None,
    user_id: str,
    gemini_client: GeminiClient | None = None,
    *,
    authenticated_user_id: str | None = None,
    preferred_language: str = "en",
) -> FeatureResponse:
    """Resume any in-progress lesson or pick the highest-priority prerequisite-ready next lesson."""
    effective_user = authenticated_user_id or user_id
    completed_ids: list[str] = []
    in_progress_ids: list[str] = []
    incorrect: list[str] = []
    fears: list[str] = []
    goals: list[str] = []
    assessment_scores: dict[str, float] = {}
    readiness: dict[str, Any] | None = None
    level = "beginner"
    scores_list: list[float] = []

    if authenticated_user_id:
        ctx = _load_supabase_learning_context(authenticated_user_id)
        completed_ids = ctx["completed_lessons"]
        in_progress_ids = ctx["in_progress_lessons"]
        incorrect = ctx["incorrect_answers"]
        fears = ctx["investment_fears"]
        goals = ctx["financial_goals"]
        assessment_scores = ctx["assessment_scores"]
        readiness = ctx["readiness_indicators"]
        level = ctx["knowledge_level"] or "beginner"
        scores_list = ctx["scores_list"]
        if preferred_language == "en" and ctx["preferred_language"]:
            preferred_language = ctx["preferred_language"]
    elif db is not None:
        profile = db.get(UserProfile, effective_user)
        rows = db.scalars(select(LearningProgress).where(LearningProgress.user_id == effective_user)).all()
        completed_ids = [r.lesson_id for r in rows if r.status == "completed"]
        in_progress_ids = [r.lesson_id for r in rows if r.status == "in_progress"]
        scores_list = [float(r.score) for r in rows]
        for r in rows:
            incorrect.extend(json.loads(r.incorrect_concepts_json or "[]"))
        fears = json.loads(profile.detected_fears_json) if profile else []
        goals = json.loads(profile.goals_json) if profile else []
        level = profile.knowledge_level if profile else "beginner"

    gaps = identify_knowledge_gaps(
        investment_fears=fears,
        assessment_scores=assessment_scores,
        incorrect_answers=incorrect,
        completed_lessons=completed_ids,
    )
    path_items, _ = _build_sequenced_path_items(
        knowledge_level=level,
        completed=set(completed_ids),
        gaps=gaps,
        financial_goals=goals,
    )

    is_resume = False
    next_item: dict[str, Any] | None = None
    if in_progress_ids:
        for ip_id in in_progress_ids:
            match = next((p for p in path_items if p["lesson_id"] == ip_id), None)
            if match:
                next_item = {**match, "reason": f"Resume your in-progress lesson: {match['title']}"}
                is_resume = True
                break
    if next_item is None and path_items:
        next_item = next((p for p in path_items if p.get("prerequisites_met")), path_items[0])

    avg_score = round(sum(scores_list) / len(scores_list), 2) if scores_list else None
    completion_bundle = calculate_learning_completion(
        completed_ids,
        readiness_indicators=readiness,
        in_progress_lessons=in_progress_ids,
        average_quiz_score=avg_score,
    )
    revision = recommend_revision(
        lesson_id=next_item["lesson_id"] if next_item else None,
        incorrect_answers=incorrect,
        knowledge_gaps=gaps["gap_topics"],
        completed_lessons=completed_ids,
    )
    components = _build_chatbot_components(
        path_items=path_items,
        completion_bundle=completion_bundle,
        gaps=gaps,
        revision=revision,
        next_lesson=next_item,
        is_resume=is_resume,
    )

    fallback = (
        f"Recommended next lesson: {next_item['title']} — {next_item['reason']}."
        if next_item
        else "All 17 starter lessons are completed! Practise in simulators to reinforce decisions."
    )
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"In language '{preferred_language}', explain warmly why this next lesson is useful for this learner "
        f"(do NOT change the chosen lesson or equate learning with financial readiness):\n"
        f"Lesson: {next_item['title'] if next_item else 'All completed'}\n"
        f"Reason from rules: {next_item['reason'] if next_item else 'Practice in simulators'}\n"
        f"Fears: {fears}",
        fallback_text=fallback,
        system_instruction=ADAPTIVE_SYSTEM_INSTRUCTION,
    )
    explanation, safety_warns = sanitize_educational_text(explanation)

    return build_response(
        feature="adaptive_learning",
        input_assumptions={"user_id": effective_user, "knowledge_level": level},
        calculated_results={
            "next_lesson": next_item,
            "is_resume": is_resume,
            "remaining_count": len(path_items),
            "course_completion": completion_bundle["course_completion"],
            "financial_readiness": completion_bundle["financial_readiness"],
            "revision_recommendation": revision,
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        available_actions=(
            [
                {
                    "action_id": "open_lesson",
                    "label": f"{'Resume' if is_resume else 'Open'} {next_item['title']}",
                    "description": next_item["reason"],
                    "target_endpoint": f"/api/education/lessons/{next_item['lesson_id']}",
                }
            ]
            if next_item
            else []
        ),
        warnings=[STANDARD_DISCLAIMERS["completion_vs_readiness"], *safety_warns],
    )


def adapt_learning_journey(
    request: AdaptLearningRequest,
    db: Session | None = None,
    *,
    authenticated_user_id: str | None = None,
    gemini_client: GeminiClient | None = None,
) -> FeatureResponse:
    """Dynamically adapt difficulty, update active learning path, and return revision guidance."""
    cfg = _cfg(request.progression_config)
    cur_level = request.current_level or "beginner"
    recent_scores = list(request.recent_scores)
    assessment_scores = dict(request.assessment_scores)
    incorrect = list(request.incorrect_answers)
    fears = list(request.investment_fears)
    completed = list(request.completed_lessons)
    readiness = request.readiness_indicators
    active_path: dict[str, Any] | None = None

    if authenticated_user_id:
        ctx = _load_supabase_learning_context(authenticated_user_id)
        active_path = ctx["active_path"]
        if request.current_level is None and ctx["knowledge_level"]:
            cur_level = ctx["knowledge_level"]
        if not recent_scores:
            recent_scores = ctx["scores_list"]
        for k, v in ctx["assessment_scores"].items():
            assessment_scores.setdefault(k, v)
        incorrect = list(dict.fromkeys([*incorrect, *ctx["incorrect_answers"]]))
        fears = list(dict.fromkeys([*fears, *ctx["investment_fears"]]))
        completed = list(dict.fromkeys([*completed, *ctx["completed_lessons"]]))
        readiness = readiness or ctx["readiness_indicators"]

    adaptation = adapt_learning_difficulty(
        current_level=cur_level,
        recent_scores=recent_scores,
        assessment_scores=assessment_scores,
        completed_lessons=completed,
        investment_fears=fears,
        incorrect_answers=incorrect,
        progression_config=cfg,
    )
    gaps = identify_knowledge_gaps(
        investment_fears=fears,
        assessment_scores=assessment_scores,
        incorrect_answers=incorrect,
        completed_lessons=completed,
        gap_threshold_pct=cfg.gap_threshold_pct,
    )
    path_items, ordered_ids = _build_sequenced_path_items(
        knowledge_level=adaptation["recommended_level"],
        completed=set(completed),
        gaps=gaps,
        financial_goals=[],
    )
    completion_bundle = calculate_learning_completion(
        completed,
        readiness_indicators=readiness,
        average_quiz_score=adaptation["average_score"],
    )

    updated_path = None
    if authenticated_user_id and active_path:
        updated_path = LearningRepository().update_path(
            active_path["id"],
            authenticated_user_id,
            {
                "knowledge_level": adaptation["recommended_level"],
                "ordered_lesson_ids": ordered_ids,
                "current_lesson_id": ordered_ids[0] if ordered_ids else active_path.get("current_lesson_id"),
            },
        )
    elif db is not None and request.user_id:
        profile = _get_or_create_profile(db, request.user_id)
        profile.knowledge_level = adaptation["recommended_level"]
        db.commit()

    next_item = path_items[0] if path_items else None
    components = _build_chatbot_components(
        path_items=path_items,
        completion_bundle=completion_bundle,
        gaps=gaps,
        revision=adaptation["revision_recommendation"],
        next_lesson=next_item,
        is_resume=False,
    )

    fallback = adaptation["reason"]
    client = gemini_client or get_gemini_client()
    explanation, used_live = client.generate_explanation(
        f"In '{request.preferred_language}', warmly explain why this rule-based adjustment helps the learner "
        f"(never equate quiz scores with financial readiness): {fallback}",
        fallback_text=fallback,
        system_instruction=ADAPTIVE_SYSTEM_INSTRUCTION,
    )
    explanation, safety_warns = sanitize_educational_text(explanation)

    return build_response(
        feature="adaptive_learning",
        input_assumptions={
            "previous_level": cur_level,
            "progression_thresholds": cfg.model_dump(),
        },
        calculated_results={
            "difficulty_adaptation": adaptation,
            "revision_recommendation": adaptation["revision_recommendation"],
            "learning_path": path_items,
            "updated_path": updated_path,
            "course_completion": completion_bundle["course_completion"],
            "financial_readiness": completion_bundle["financial_readiness"],
            "chatbot_components": components,
            "ai_mode": "live_gemini" if used_live else "demo_fallback",
        },
        educational_explanation=explanation,
        warnings=[STANDARD_DISCLAIMERS["completion_vs_readiness"], *safety_warns],
    )
