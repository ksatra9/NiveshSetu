"""API routes for Feature 2 — Independent Personalised Financial Education."""

from typing import Literal, Optional
from fastapi import APIRouter, Depends, Query
from app.database.auth import AuthenticatedUser, get_optional_user
from app.schemas.common import FeatureResponse, build_response
from app.schemas.education import ExplainConceptRequest, PersonaliseLessonRequest
from app.services.financial_education.service import (
    _build_chatbot_components,
    explain_financial_concept,
    get_financial_lesson,
    get_financial_topics,
    get_related_simulation,
    personalise_financial_lesson,
)

router = APIRouter(prefix="/api/education", tags=["Financial Education"])


@router.get("/topics", response_model=FeatureResponse, summary="List all 17 financial education topics")
def get_topics_endpoint(
    difficulty: Optional[Literal["beginner", "intermediate", "advanced"]] = Query(default=None),
    category: Optional[str] = Query(default=None),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return get_financial_topics(
        difficulty=difficulty,
        category=category,
        authenticated_user_id=user.user_id if user else None,
    )


@router.get(
    "/lessons/{lesson_id}",
    response_model=FeatureResponse,
    summary="Fetch a structured lesson (optionally personalised with Python examples & Gemini)",
)
def get_lesson_endpoint(
    lesson_id: str,
    personalise: bool = Query(default=False),
    knowledge_level: Literal["beginner", "intermediate", "advanced"] = Query(default="beginner"),
    preferred_language: str = Query(default="en"),
    occupation: Optional[str] = Query(default=None),
    monthly_income: Optional[float] = Query(default=None, ge=0),
    consent_given: bool = Query(default=False),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    if personalise:
        req = PersonaliseLessonRequest(
            lesson_id=lesson_id,
            knowledge_level=knowledge_level,
            preferred_language=preferred_language,
            occupation=occupation,
            monthly_income=monthly_income,
            consent_given=consent_given,
        )
        return personalise_financial_lesson(
            req,
            authenticated_user_id=user.user_id if user else None,
        )

    lesson = get_financial_lesson(
        lesson_id,
        occupation=occupation,
        monthly_income=monthly_income,
        consent_given=consent_given,
        preferred_language=preferred_language,
    )
    related_sim = get_related_simulation(lesson_id)
    num_example = lesson["personalised_numerical_example"]
    knowledge_check = lesson["knowledge_check"]
    suggested_next = lesson["suggested_next_topic"]

    chatbot_components = _build_chatbot_components(
        lesson=lesson,
        explanation=lesson["simple_explanation"],
        analogy=lesson["real_life_analogy"],
        numerical_example=num_example,
        knowledge_check=knowledge_check,
        related_sim=related_sim,
        suggested_next_topic=suggested_next,
    )

    return build_response(
        feature="financial_education",
        input_assumptions={
            "lesson_id": lesson_id,
            "personalise": False,
            "knowledge_level": knowledge_level,
            "preferred_language": preferred_language,
            "consent_applied": bool(num_example["used_personal_income"]),
        },
        calculated_results={
            "lesson": lesson,
            "related_simulation": related_sim,
            "numerical_example": num_example,
            "knowledge_check": knowledge_check,
            "suggested_next_topic": suggested_next,
            "chatbot_components": chatbot_components,
            "ai_mode": "reviewed_static",
        },
        educational_explanation=lesson["simple_explanation"],
        chart_data=num_example["chart_data"],
        available_actions=[
            {
                "action_id": "open_simulation",
                "label": related_sim.get("button_label", f"Practice in {related_sim['name']}"),
                "description": related_sim["description"],
                "target_endpoint": related_sim["endpoint"],
            },
            {
                "action_id": "mark_complete",
                "label": "Complete Lesson",
                "description": "Record completion in your adaptive learning journey.",
                "target_endpoint": "/api/learning/complete",
            },
        ],
    )


@router.post(
    "/explain",
    response_model=FeatureResponse,
    summary="Explain a financial concept grounded in starter lessons, Python math, and Gemini",
)
def explain_concept_endpoint(
    payload: ExplainConceptRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return explain_financial_concept(
        payload,
        authenticated_user_id=user.user_id if user else None,
    )


@router.post(
    "/personalise",
    response_model=FeatureResponse,
    summary="Personalise a lesson across all 10 learner inputs with deterministic Python calculations",
)
def personalise_lesson_endpoint(
    payload: PersonaliseLessonRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return personalise_financial_lesson(
        payload,
        authenticated_user_id=user.user_id if user else None,
    )
