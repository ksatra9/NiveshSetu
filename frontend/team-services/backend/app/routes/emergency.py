"""API routes for Feature 4 — Financial Emergency Simulator."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.emergency import EmergencyCompareRequest, EmergencySimulationRequest
from app.services.emergency_simulator.service import (
    compare_emergency_scenarios,
    get_emergency_history,
    list_emergency_scenarios,
    run_emergency_simulation,
)

router = APIRouter(prefix="/api/emergency", tags=["Emergency Simulator"])


@router.get("/scenarios", response_model=FeatureResponse, summary="List all 7 supported emergency scenarios")
def get_scenarios_endpoint() -> FeatureResponse:
    return list_emergency_scenarios()


@router.get("/history", response_model=FeatureResponse, summary="List authenticated user's emergency simulations")
def get_history_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_emergency_history(user.user_id, limit=limit)


@router.post("/simulate", response_model=FeatureResponse, summary="Run 3-timeline deterministic emergency simulation")
def simulate_endpoint(
    payload: EmergencySimulationRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return run_emergency_simulation(payload, authenticated_user_id=user.user_id if user else None)


@router.post("/compare", response_model=FeatureResponse, summary="Compare multiple emergency scenarios side by side")
def compare_endpoint(
    payload: EmergencyCompareRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return compare_emergency_scenarios(payload, authenticated_user_id=user.user_id if user else None)
