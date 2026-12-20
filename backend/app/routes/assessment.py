"""API routes for Feature 11 — Interactive Financial Assessment."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.assessment import StartAssessmentRequest, SubmitAnswerRequest
from app.schemas.common import FeatureResponse
from app.services.financial_assessment.service import (
    evaluate_answer,
    generate_assessment,
    generate_assessment_feedback,
    get_assessment_history,
    get_assessment_session,
)

router = APIRouter(prefix="/api/assessment", tags=["Financial Assessment"])


@router.get("/history", response_model=FeatureResponse, summary="List authenticated user's assessment sessions")
def assessment_history_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_assessment_history(user.user_id, limit=limit)


@router.post("/start", response_model=FeatureResponse, summary="Start balanced multi-format financial assessment")
def start_assessment_endpoint(
    payload: StartAssessmentRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return generate_assessment(db, payload, authenticated_user_id=user.user_id if user else None)


@router.post("/answer", response_model=FeatureResponse, summary="Submit and deterministically grade one answer (no duplicates)")
def submit_answer_endpoint(
    payload: SubmitAnswerRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return evaluate_answer(
        db,
        session_id=payload.session_id,
        question_id=payload.question_id,
        user_answer=payload.user_answer,
        authenticated_user_id=user.user_id if user else None,
    )


@router.get("/results/{session_id}", response_model=FeatureResponse, summary="Get topic-wise assessment results and recommendations")
def results_endpoint(session_id: str, db: Session = Depends(get_db), user: Optional[AuthenticatedUser] = Depends(get_optional_user)) -> FeatureResponse:
    from app.services.financial_assessment.service import require_owner
    require_owner(db, session_id, user.user_id if user else None)
    return generate_assessment_feedback(db, session_id)


@router.get("/{session_id}", response_model=FeatureResponse, summary="Get assessment session status and next unanswered question")
def get_session_endpoint(session_id: str, db: Session = Depends(get_db), user: Optional[AuthenticatedUser] = Depends(get_optional_user)) -> FeatureResponse:
    from app.services.financial_assessment.service import require_owner
    require_owner(db, session_id, user.user_id if user else None)
    return get_assessment_session(db, session_id)
