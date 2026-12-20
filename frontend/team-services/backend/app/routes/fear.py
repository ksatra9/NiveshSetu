"""API routes for Feature 1 — Independent Investment Fear Detection."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.fear import FearDetectRequest
from app.services.fear_detection.service import (
    detect_investment_fear,
    get_user_fear_history,
    list_fear_categories,
)

router = APIRouter(prefix="/api/fear", tags=["Fear Detection"])


@router.post(
    "/detect",
    response_model=FeatureResponse,
    summary="Detect investment fears, build chatbot components, and map learning activities",
)
def detect_fear_endpoint(
    payload: FearDetectRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return detect_investment_fear(
        payload,
        authenticated_user_id=user.user_id if user else None,
    )


@router.get(
    "/history",
    response_model=FeatureResponse,
    summary="Retrieve authenticated user's persisted investment fear detection history",
)
def fear_history_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_user_fear_history(user.user_id, limit=limit, offset=offset)


@router.get(
    "/categories",
    response_model=FeatureResponse,
    summary="List all 10 reviewed investment fear categories and their feature mappings",
)
def fear_categories_endpoint() -> FeatureResponse:
    return list_fear_categories()
