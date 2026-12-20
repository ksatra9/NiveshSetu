"""API routes for Feature 6 — Parallel Financial Lives Simulator."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.parallel import ParallelLivesRequest, ParallelScenariosRequest
from app.services.parallel_lives.service import (
    compare_parallel_lives,
    get_parallel_history,
    simulate_return_scenarios,
)

router = APIRouter(prefix="/api/parallel", tags=["Parallel Lives"])


@router.get("/history", response_model=FeatureResponse, summary="List authenticated user's parallel lives simulations")
def get_history_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_parallel_history(user.user_id, limit=limit)


@router.post("/compare", response_model=FeatureResponse, summary="Compare Cash, FD, Gold, and Mutual Funds across scenarios")
def compare_parallel_endpoint(
    payload: ParallelLivesRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return compare_parallel_lives(payload, authenticated_user_id=user.user_id if user else None)


@router.post("/scenarios", response_model=FeatureResponse, summary="Compare return scenarios with optional seeded Monte Carlo")
def scenarios_parallel_endpoint(
    payload: ParallelScenariosRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return simulate_return_scenarios(payload, authenticated_user_id=user.user_id if user else None)
