"""API routes for Feature 7 — Life Decision Simulator."""

from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.database.auth import AuthenticatedUser, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.life import LifeDecisionRequest, RestartLifeSimRequest, StartLifeSimRequest
from app.services.life_decision.service import (
    generate_annual_review,
    get_life_state,
    restart_life_simulation,
    start_life_simulation,
    update_virtual_financial_state,
)

router = APIRouter(prefix="/api/life", tags=["Life Decision Simulator"])


@router.post("/start", response_model=FeatureResponse, summary="Start a new 12-month virtual financial life")
def start_life_endpoint(
    payload: StartLifeSimRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return start_life_simulation(db, payload, authenticated_user_id=user.user_id if user else None)


@router.get("/state/{session_id}", response_model=FeatureResponse, summary="Get current virtual financial life state")
def get_life_state_endpoint(
    session_id: str,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return get_life_state(db, session_id, authenticated_user_id=user.user_id if user else None)


@router.post("/decision", response_model=FeatureResponse, summary="Submit a monthly decision (idempotent atomic update)")
def submit_decision_endpoint(
    payload: LifeDecisionRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return update_virtual_financial_state(
        db,
        session_id=payload.session_id,
        option_id=payload.option_id,
        authenticated_user_id=user.user_id if user else None,
        idempotency_key=payload.idempotency_key,
        preferred_language=payload.preferred_language,
    )


@router.get("/report/{session_id}", response_model=FeatureResponse, summary="Generate annual financial resilience report")
def get_report_endpoint(
    session_id: str,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return generate_annual_review(db, session_id, authenticated_user_id=user.user_id if user else None)


@router.post("/restart", response_model=FeatureResponse, summary="Restart a 12-month life simulation cleanly")
def restart_life_endpoint(
    payload: RestartLifeSimRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return restart_life_simulation(
        db,
        payload.session_id,
        goal_name=payload.goal_name,
        goal_target=payload.goal_target,
        authenticated_user_id=user.user_id if user else None,
    )
