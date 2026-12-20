"""API routes for Feature 9 — Financial Goal Planning & CRUD."""

from typing import Optional
from fastapi import APIRouter, Depends
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.common import FeatureResponse
from app.schemas.goals import (
    GoalCompareRequest,
    GoalCreateRequest,
    GoalSimulateRequest,
    GoalUpdateRequest,
)
from app.services.goal_planning.service import (
    compare_goal_scenarios,
    create_financial_goal,
    delete_financial_goal,
    list_financial_goals,
    simulate_goal_plan,
    update_goal_progress,
)

router = APIRouter(prefix="/api/goals", tags=["Goal Planning"])


@router.post("", response_model=FeatureResponse, summary="Create a saved financial goal (auth required)")
def create_goal_endpoint(
    payload: GoalCreateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return create_financial_goal(user.user_id, payload)


@router.get("", response_model=FeatureResponse, summary="List authenticated user's saved financial goals")
def list_goals_endpoint(
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return list_financial_goals(user.user_id)


@router.post("/simulate", response_model=FeatureResponse, summary="Simulate inflation-adjusted financial goal plan")
def simulate_goal_endpoint(
    payload: GoalSimulateRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return simulate_goal_plan(payload, authenticated_user_id=user.user_id if user else None)


@router.post("/compare", response_model=FeatureResponse, summary="Compare contribution and hypothetical return alternatives")
def compare_goals_endpoint(
    payload: GoalCompareRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return compare_goal_scenarios(payload, authenticated_user_id=user.user_id if user else None)


@router.patch("/{goal_id}", response_model=FeatureResponse, summary="Update an owned financial goal")
def update_goal_endpoint(
    goal_id: str,
    payload: GoalUpdateRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return update_goal_progress(user.user_id, goal_id, payload)


@router.delete("/{goal_id}", response_model=FeatureResponse, summary="Delete an owned financial goal")
def delete_goal_endpoint(
    goal_id: str,
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return delete_financial_goal(user.user_id, goal_id)
