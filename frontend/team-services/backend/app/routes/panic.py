"""API routes for Feature 5 — Investment Panic Simulator."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.panic import PanicCompareRequest, PanicDecisionRequest, PanicSimulateRequest
from app.services.panic_simulator.service import (
    compare_investment_decisions,
    evaluate_panic_decision,
    get_panic_history,
    simulate_market_crash,
)

router = APIRouter(prefix="/api/panic", tags=["Panic Simulator"])


@router.get("/history", response_model=FeatureResponse, summary="List authenticated user's panic simulations")
def get_history_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_panic_history(user.user_id, limit=limit)


@router.post("/simulate", response_model=FeatureResponse, summary="Simulate a hypothetical 10%–50% market decline")
def simulate_crash_endpoint(
    payload: PanicSimulateRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return simulate_market_crash(payload, authenticated_user_id=user.user_id if user else None)


@router.post("/decision", response_model=FeatureResponse, summary="Evaluate a virtual investor decision across 5 market paths")
def evaluate_decision_endpoint(
    payload: PanicDecisionRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return evaluate_panic_decision(payload, authenticated_user_id=user.user_id if user else None)


@router.post("/compare", response_model=FeatureResponse, summary="Compare selling, holding, and adding capital across 5 paths")
def compare_decisions_endpoint(
    payload: PanicCompareRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return compare_investment_decisions(payload, authenticated_user_id=user.user_id if user else None)
