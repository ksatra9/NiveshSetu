"""API routes for Feature 3 — Independent Adaptive Learning Journey."""

from typing import Optional
from app.config import get_settings
from fastapi import HTTPException, APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.learning import (
    AdaptLearningRequest,
    CompleteLessonRequest,
    LearningPathRequest,
)
from app.services.adaptive_learning.service import (
    adapt_learning_journey,
    generate_learning_path,
    get_learning_progress,
    select_next_lesson,
    update_learning_progress,
)

router = APIRouter(prefix="/api/learning", tags=["Adaptive Learning"])


@router.post("/path", response_model=FeatureResponse, summary="Generate rule-based adaptive learning path")
def generate_path_endpoint(
    payload: LearningPathRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return generate_learning_path(
        payload,
        db=db,
        authenticated_user_id=user.user_id if user else None,
    )


@router.get("/progress", response_model=FeatureResponse, summary="Get authenticated user's learning progress & completion report")
def get_authenticated_progress_endpoint(
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_learning_progress(None, user.user_id, authenticated_user_id=user.user_id)


@router.get("/progress/{user_id}", response_model=FeatureResponse, summary="Get stored learning progress for a user (legacy demo route)")
def get_progress_endpoint(user_id: str, db: Session = Depends(get_db)) -> FeatureResponse:
    if not get_settings().DEMO_MODE:
        raise HTTPException(404, "Use authenticated progress.")
    return get_learning_progress(db, user_id)


@router.post("/complete", response_model=FeatureResponse, summary="Record lesson quiz score, apply progression rules, and persist progress")
def complete_lesson_endpoint(
    payload: CompleteLessonRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return update_learning_progress(
        db,
        user_id=user.user_id if user else (payload.user_id or "demo_user"),
        lesson_id=payload.lesson_id,
        score=payload.score,
        incorrect_concepts=payload.incorrect_concepts,
        authenticated_user_id=user.user_id if user else None,
        progression_config=payload.progression_config,
        preferred_language=payload.preferred_language,
    )


@router.get("/next", response_model=FeatureResponse, summary="Resume or select the next prerequisite-ready lesson for authenticated user")
def next_authenticated_lesson_endpoint(
    preferred_language: str = Query(default="en"),
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return select_next_lesson(
        None,
        user.user_id,
        authenticated_user_id=user.user_id,
        preferred_language=preferred_language,
    )


@router.get("/next/{user_id}", response_model=FeatureResponse, summary="Select the next highest-priority lesson (legacy demo route)")
def next_lesson_endpoint(user_id: str, db: Session = Depends(get_db)) -> FeatureResponse:
    if not get_settings().DEMO_MODE:
        raise HTTPException(404, "Use authenticated lesson selection.")
    return select_next_lesson(db, user_id)


@router.post("/adapt", response_model=FeatureResponse, summary="Adapt learning difficulty and revision plan using configurable rule thresholds")
def adapt_learning_endpoint(
    payload: AdaptLearningRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return adapt_learning_journey(
        payload,
        db=db,
        authenticated_user_id=user.user_id if user else None,
    )
