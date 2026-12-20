"""API routes for Supabase Auth, User Profile, Consent, and Financial Profile."""

from fastapi import APIRouter, Depends
from app.config import get_settings
from app.core.exceptions import InvalidInputError
from app.database.auth import AuthenticatedUser, DEMO_TOKEN_PREFIX, get_current_user
from app.database.repositories import FinancialProfileRepository, ProfileRepository
from app.database.supabase_client import DEMO_USER_ID, get_supabase_gateway
from app.schemas.auth import (
    ConsentUpdateRequest,
    FinancialProfileUpsertRequest,
    LoginRequest,
    ProfileUpdateRequest,
    ResetPasswordRequest,
    SignupRequest,
)

def auth_client():
    from supabase import create_client
    settings = get_settings()
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_PUBLISHABLE_KEY).auth


router = APIRouter(tags=["Auth & Profiles"])


@router.post("/api/auth/demo")
def demo_session():
    settings = get_settings()
    if not settings.DEMO_MODE or settings.APP_ENV == "production" or get_supabase_gateway().is_live:
        raise InvalidInputError("Demo disabled.")
    return {"access_token": DEMO_TOKEN_PREFIX + DEMO_USER_ID}


@router.post("/api/auth/signup", summary="Sign up via Supabase Auth")
def signup_endpoint(payload: SignupRequest) -> dict:
    gw = get_supabase_gateway()
    if gw.is_live:
        res = auth_client().sign_up({
            "email": payload.email,
            "password": payload.password,
            "options": {"data": {"full_name": payload.full_name, "preferred_language": payload.preferred_language}},
        })
        return {"user_id": str(res.user.id) if res.user else None, "session": bool(res.session), "mode": "live"}

    # Demo / offline mode signup
    if not get_settings().DEMO_MODE:
        raise InvalidInputError("Configure SUPABASE_URL to enable live signup.")
    import uuid

    uid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"niveshsetu:{payload.email.lower()}"))
    gw.memory_store.auth_users[payload.email.lower()] = {"id": uid, "email": payload.email, "full_name": payload.full_name}
    ProfileRepository(gw).upsert_profile(uid, {"full_name": payload.full_name, "preferred_language": payload.preferred_language, "is_demo_user": False})
    return {
        "user_id": uid,
        "email": payload.email,
        "access_token": f"{DEMO_TOKEN_PREFIX}{uid}",
        "token_type": "bearer",
        "mode": "demo_offline",
    }


@router.post("/api/auth/login", summary="Log in via Supabase Auth")
def login_endpoint(payload: LoginRequest) -> dict:
    gw = get_supabase_gateway()
    if gw.is_live:
        from fastapi import HTTPException
        try:
            res = auth_client().sign_in_with_password({"email": payload.email, "password": payload.password})
        except Exception:
            raise HTTPException(401, "Sign-in failed.") from None
        return {
            "user_id": str(res.user.id),
            "email": res.user.email,
            "access_token": res.session.access_token,
            "token_type": "bearer",
            "mode": "live",
        }

    if not get_settings().DEMO_MODE:
        raise InvalidInputError("Configure SUPABASE_URL to enable live login.")
    user = gw.memory_store.auth_users.get(payload.email.lower())
    uid = user["id"] if user else DEMO_USER_ID
    return {
        "user_id": uid,
        "email": payload.email,
        "access_token": f"{DEMO_TOKEN_PREFIX}{uid}",
        "token_type": "bearer",
        "mode": "demo_offline",
    }


@router.post("/api/auth/logout", summary="Log out current session")
def logout_endpoint(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    gw = get_supabase_gateway()
    if gw.is_live:
        try:
            gw.raw_client.auth.admin.sign_out(user.access_token, scope="local")
        except Exception:
            pass
    return {"status": "logged_out", "user_id": user.user_id}


@router.post("/api/auth/reset-password", summary="Trigger Supabase Auth password reset email")
def reset_password_endpoint(payload: ResetPasswordRequest) -> dict:
    gw = get_supabase_gateway()
    if gw.is_live:
        auth_client().reset_password_email(payload.email)
        return {"status": "reset_email_requested", "mode": "live"}
    return {"status": "reset_email_requested", "mode": "demo_offline"}


@router.get("/api/auth/me", summary="Return authenticated user derived strictly from token")
def me_endpoint(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    profile = ProfileRepository().get_by_id(user.user_id)
    return {"user_id": user.user_id, "email": user.email, "is_demo": user.is_demo, "profile": profile}


@router.get("/api/profile", summary="Get authenticated user's profile")
def get_profile_endpoint(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return {"profile": ProfileRepository().get_by_id(user.user_id)}


@router.patch("/api/profile", summary="Update user-editable profile fields")
def update_profile_endpoint(payload: ProfileUpdateRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    patch = payload.model_dump(exclude_none=True)
    return {"profile": ProfileRepository().upsert_profile(user.user_id, patch, is_service_role=False)}


@router.post("/api/profile/onboarding", summary="Complete user onboarding")
def onboarding_endpoint(payload: ProfileUpdateRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    patch = {**payload.model_dump(exclude_none=True), "onboarding_completed": True}
    return {"profile": ProfileRepository().upsert_profile(user.user_id, patch, is_service_role=True)}


@router.post("/api/profile/consent", summary="Grant or revoke financial data consent")
def consent_endpoint(payload: ConsentUpdateRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return {"profile": ProfileRepository().update_consent(user.user_id, payload.financial_data_consent)}


@router.delete("/api/profile/data", summary="Delete all user-owned application data")
def delete_data_endpoint(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    ProfileRepository().delete_user_data(user.user_id)
    return {"status": "user_data_deleted", "user_id": user.user_id}


@router.get("/api/financial-profile", summary="Get authenticated user's financial profile")
def get_fp_endpoint(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return {"financial_profile": FinancialProfileRepository().get_by_user(user.user_id)}


@router.put("/api/financial-profile", summary="Upsert authenticated user's financial profile")
def upsert_fp_endpoint(payload: FinancialProfileUpsertRequest, user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    saved = FinancialProfileRepository().upsert_for_user(user.user_id, payload.model_dump())
    return {"financial_profile": saved}
