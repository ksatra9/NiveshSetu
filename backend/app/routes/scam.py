"""API routes for Feature 8 — Investment Scam Awareness."""

from typing import Optional
from fastapi import APIRouter, Depends, Query
from app.database.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.schemas.common import FeatureResponse, build_response
from app.schemas.scam import ScamAnalyseRequest, ScamDecisionRequest
from app.services.scam_awareness.service import (
    evaluate_scam_decision,
    get_scam_history,
    identify_scam_warning_signs,
    list_public_scam_scenarios,
)

router = APIRouter(prefix="/api/scam", tags=["Scam Awareness"])


@router.get("/scenarios", response_model=FeatureResponse, summary="List all 10 fictional scam awareness scenarios (answer keys hidden)")
def list_scenarios_endpoint() -> FeatureResponse:
    scenarios = list_public_scam_scenarios()
    return build_response(
        feature="scam_awareness",
        input_assumptions={},
        calculated_results={"total_scenarios": len(scenarios), "scenarios": scenarios},
        educational_explanation=(
            f"Practice spotting red flags across {len(scenarios)} fictional scam education scenarios. "
            "Answer keys remain server-side until you submit your decision."
        ),
    )


@router.get("/history", response_model=FeatureResponse, summary="Retrieve authenticated user's scam awareness attempts & score")
def get_history_endpoint(
    limit: int = Query(default=20, ge=1, le=100),
    user: AuthenticatedUser = Depends(get_current_user),
) -> FeatureResponse:
    return get_scam_history(user.user_id, limit=limit)


@router.post("/analyse", response_model=FeatureResponse, summary="Analyse suspicious offer text for educational red flags")
def analyse_message_endpoint(payload: ScamAnalyseRequest) -> FeatureResponse:
    return identify_scam_warning_signs(
        payload.message_text,
        channel=payload.channel,
        preferred_language=payload.preferred_language,
    )


@router.post("/decision", response_model=FeatureResponse, summary="Evaluate learner response to a fictional scam scenario")
def evaluate_decision_endpoint(
    payload: ScamDecisionRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> FeatureResponse:
    return evaluate_scam_decision(
        payload.scenario_id,
        payload.selected_option_id,
        assessment_answer=payload.assessment_answer,
        authenticated_user_id=user.user_id if user else None,
        conversation_id=payload.conversation_id,
        preferred_language=payload.preferred_language,
    )
