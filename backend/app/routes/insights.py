"""API routes for Feature 10 — Personalised Financial Insights."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.insights import InsightsAnalyseRequest
from app.services.financial_insights.service import (
    generate_financial_insights,
    get_insights_categories,
    get_insights_history,
    get_insights_summary,
)

router = APIRouter(prefix="/api/insights", tags=["Financial Insights"])


@router.post("/analyse", response_model=FeatureResponse, summary="Analyse consented transactions with NumPy/Pandas statistics")
def analyse_insights_endpoint(
    payload: InsightsAnalyseRequest,
    db: Session = Depends(get_db),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return generate_financial_insights(
        db,
        payload,
        authenticated_user_id=user.user_id if user else None,
    )


@router.get("/summary", response_model=FeatureResponse, summary="Get authenticated user's latest insight summary")
def get_auth_insights_summary_endpoint(
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_insights_summary(None, user.user_id, authenticated_user_id=user.user_id)


@router.get("/history", response_model=FeatureResponse, summary="List authenticated user's insight history")
def get_insights_history_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_insights_history(user.user_id, limit=limit)


@router.get("/categories", response_model=FeatureResponse, summary="Get authenticated user's spending category breakdown")
def get_insights_categories_endpoint(
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_insights_categories(user.user_id)


@router.get("/summary/{user_id}", response_model=FeatureResponse, summary="Get latest stored insights summary (legacy demo route)")
def get_insights_summary_endpoint(user_id: str, db: Session = Depends(get_db)) -> FeatureResponse:
    from app.config import get_settings
    from fastapi import HTTPException
    if not get_settings().DEMO_MODE:
        raise HTTPException(404, "Use authenticated insights.")
    return get_insights_summary(db, user_id)
