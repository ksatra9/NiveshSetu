"""API routes for the five standalone AI-independent financial dashboards."""

from fastapi import APIRouter, Depends, Query
from app.database.auth import AuthenticatedUser, get_current_user
from app.schemas.dashboards import (
    AdaptiveSIPComputeRequest,
    AdaptiveSIPPlanRequest,
    DigitalTwinRequest,
    TransactionIngestRequest,
    VirtualDepositRequest,
    VirtualInvestRequest,
)
from app.services.dashboards.service import (
    build_analytics_snapshot,
    compute_adaptive_sip_month,
    compute_financial_readiness,
    get_adaptive_sip_overview,
    get_shadow_wallet_overview,
    ingest_and_analyse_transactions,
    run_financial_digital_twin,
    save_adaptive_sip_plan,
    shadow_deposit,
    shadow_invest,
    shadow_redeem,
)

router = APIRouter(prefix="/api/dashboards", tags=["Standalone Dashboards"])


@router.get("/readiness", summary="Dashboard 1: Financial Readiness Engine (no AI required)")
def readiness_endpoint(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return compute_financial_readiness(user.user_id)


@router.post("/digital-twin", summary="Dashboard 2: Financial Digital Twin projection (no AI required)")
def digital_twin_endpoint(payload: DigitalTwinRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return run_financial_digital_twin(user.user_id, payload)


@router.get("/shadow-wallet", summary="Dashboard 3: Shadow Investment Engine overview (no AI required)")
def shadow_wallet_endpoint(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return get_shadow_wallet_overview(user.user_id)


@router.post("/shadow-wallet/deposit", summary="Credit virtual educational funds to shadow wallet")
def shadow_deposit_endpoint(payload: VirtualDepositRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return shadow_deposit(user.user_id, payload)


@router.post("/shadow-wallet/invest", summary="Execute a virtual investment using synthetic prices")
def shadow_invest_endpoint(payload: VirtualInvestRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return shadow_invest(user.user_id, payload)


@router.post("/shadow-wallet/redeem", summary="Reduce a virtual investment and return virtual cash to wallet")
def shadow_redeem_endpoint(payload: VirtualInvestRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return shadow_redeem(user.user_id, payload)


@router.get("/adaptive-sip", summary="Dashboard 4: Adaptive SIP Engine overview (no AI required)")
def adaptive_sip_overview_endpoint(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return get_adaptive_sip_overview(user.user_id)


@router.post("/adaptive-sip/plan", summary="Create/update adaptive virtual SIP plan")
def adaptive_sip_plan_endpoint(payload: AdaptiveSIPPlanRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return save_adaptive_sip_plan(user.user_id, payload)


@router.post("/adaptive-sip/compute", summary="Compute and persist monthly adaptive virtual SIP")
def adaptive_sip_compute_endpoint(payload: AdaptiveSIPComputeRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return compute_adaptive_sip_month(user.user_id, payload)


@router.get("/analytics", summary="Dashboard 5: Financial Analytics Dashboard (no AI required)")
def analytics_overview_endpoint(
    period_start: str = Query(default="2026-09-01"),
    period_end: str = Query(default="2026-11-30"),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return build_analytics_snapshot(user.user_id, period_start=period_start, period_end=period_end)


@router.post("/analytics/transactions", summary="Ingest deduplicated transactions & credit virtual round-ups")
def ingest_transactions_endpoint(payload: TransactionIngestRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return ingest_and_analyse_transactions(user.user_id, payload)
