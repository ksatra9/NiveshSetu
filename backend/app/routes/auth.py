"""API routes for Supabase Auth, User Profile, Consent, and Financial Profile."""

from fastapi import APIRouter, Depends, HTTPException, Request
import hashlib
import hmac
import secrets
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
    ResendConfirmationRequest,
    RefreshRequest,
    ResetPasswordRequest,
    SignupRequest,
    UpdatePasswordRequest,
)

def auth_client():
    from supabase import create_client
    settings = get_settings()
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_PUBLISHABLE_KEY).auth


router = APIRouter(tags=["Auth & Profiles"])
_CANONICAL_APP_ORIGIN = "https://niveshsetu-ai.vercel.app"


def _auth_redirect_origin(request: Request) -> str:
    settings = get_settings()
    request_origin = request.headers.get("origin", "").rstrip("/")
    allowed = {origin.rstrip("/") for origin in settings.allowed_origins_list}
    if request_origin and request_origin in allowed:
        return request_origin
    if request_origin == _CANONICAL_APP_ORIGIN:
        return request_origin
    configured_origin = settings.PUBLIC_APP_URL.rstrip("/")
    if configured_origin:
        return configured_origin
    if settings.APP_ENV != "production":
        return "http://127.0.0.1:5173"
    return _CANONICAL_APP_ORIGIN


def _safe_auth_error(exc: Exception, flow: str) -> tuple[int, str]:
    """Translate known Supabase Auth failures without returning provider details."""
    message = str(exc).lower()
    if "email address not authorized" in message or "email_address_not_authorized" in message:
        return 503, "Supabase email delivery is restricted for this address. Configure a custom SMTP provider in Supabase Auth, then retry."
    if "over_email_send_rate_limit" in message or "email rate limit exceeded" in message:
        return 429, "Too many verification emails were requested. Wait before retrying or configure a custom SMTP provider."
    if flow == "login" and "email not confirmed" in message:
        return 403, "Email verification is required. Check your inbox or request a new verification link."
    if flow == "login":
        return 401, "Sign-in failed. Check your email and password, or create an account if you have not registered yet."
    return 400, "Account request failed. Check your details and try again."


@router.post("/api/auth/demo")
def demo_session():
    settings = get_settings()
    if not settings.DEMO_MODE or get_supabase_gateway().is_live:
        raise InvalidInputError("Demo disabled.")
    return {"access_token": DEMO_TOKEN_PREFIX + DEMO_USER_ID}


@router.post("/api/auth/signup", summary="Sign up via Supabase Auth")
def signup_endpoint(payload: SignupRequest, request: Request) -> dict:
    gw = get_supabase_gateway()
    if gw.is_live:
        redirect_origin = _auth_redirect_origin(request)
        if not redirect_origin:
            raise InvalidInputError("Configure PUBLIC_APP_URL for verification redirects.")
        try:
            res = auth_client().sign_up({
                "email": payload.email,
                "password": payload.password,
                "options": {
                    "data": {"full_name": payload.full_name, "preferred_language": payload.preferred_language},
                    "email_redirect_to": redirect_origin + "/",
                },
            })
        except Exception as exc:
            status_code, message = _safe_auth_error(exc, "signup")
            raise HTTPException(status_code, message) from None
        return {
            "user_id": str(res.user.id) if res.user else None,
            "email": res.user.email if res.user else payload.email,
            "access_token": res.session.access_token if res.session else None,
            "refresh_token": res.session.refresh_token if res.session else None,
            "session": bool(res.session),
            "mode": "live",
        }

    # Demo / offline mode signup
    settings = get_settings()
    if not settings.DEMO_MODE or settings.APP_ENV == "production":
        raise InvalidInputError("Configure SUPABASE_URL to enable live signup.")
    import uuid

    email = payload.email.strip().lower()
    if email in gw.memory_store.auth_users:
        raise HTTPException(409, "An account with this email already exists.")
    uid = str(uuid.uuid4())
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(payload.password.encode(), salt=salt, n=2**14, r=8, p=1)
    gw.memory_store.auth_users[email] = {"id": uid, "email": email, "full_name": payload.full_name,
                                         "password_salt": salt.hex(), "password_hash": digest.hex()}
    ProfileRepository(gw).upsert_profile(uid, {"full_name": payload.full_name, "preferred_language": payload.preferred_language, "is_demo_user": False})
    return {
        "user_id": uid,
        "email": payload.email,
        "access_token": f"{DEMO_TOKEN_PREFIX}{uid}",
        "token_type": "bearer",
        "mode": "demo_offline",
    }


@router.post("/api/auth/resend-confirmation", summary="Resend a Supabase signup verification email")
def resend_confirmation_endpoint(payload: ResendConfirmationRequest, request: Request) -> dict:
    gateway = get_supabase_gateway()
    if not gateway.is_live:
        raise InvalidInputError("Email verification requires live Supabase Auth.")
    redirect_origin = _auth_redirect_origin(request)
    if not redirect_origin:
        raise InvalidInputError("Configure PUBLIC_APP_URL for verification redirects.")
    try:
        auth_client().resend({
            "type": "signup",
            "email": payload.email,
            "options": {"email_redirect_to": redirect_origin + "/"},
        })
    except Exception as exc:
        status_code, message = _safe_auth_error(exc, "resend")
        raise HTTPException(status_code, message) from None
    return {"status": "verification_email_requested", "mode": "live"}


@router.post("/api/auth/login", summary="Log in via Supabase Auth")
def login_endpoint(payload: LoginRequest) -> dict:
    gw = get_supabase_gateway()
    if gw.is_live:
        from fastapi import HTTPException
        try:
            res = auth_client().sign_in_with_password({"email": payload.email, "password": payload.password})
        except Exception as exc:
            status_code, message = _safe_auth_error(exc, "login")
            raise HTTPException(status_code, message) from None
        return {
            "user_id": str(res.user.id),
            "email": res.user.email,
            "access_token": res.session.access_token,
            "refresh_token": res.session.refresh_token,
            "token_type": "bearer",
            "mode": "live",
        }

    settings = get_settings()
    if not settings.DEMO_MODE or settings.APP_ENV == "production":
        raise InvalidInputError("Configure SUPABASE_URL to enable live login.")
    user = gw.memory_store.auth_users.get(payload.email.strip().lower())
    valid = False
    if user and user.get("password_salt") and user.get("password_hash"):
        digest = hashlib.scrypt(payload.password.encode(), salt=bytes.fromhex(user["password_salt"]), n=2**14, r=8, p=1)
        valid = hmac.compare_digest(digest.hex(), user["password_hash"])
    if not valid:
        raise HTTPException(401, "Email or password is incorrect.")
    uid = user["id"]
    return {
        "user_id": uid,
        "email": payload.email,
        "access_token": f"{DEMO_TOKEN_PREFIX}{uid}",
        "token_type": "bearer",
        "mode": "demo_offline",
    }


@router.post("/api/auth/refresh", summary="Refresh a Supabase Auth session")
def refresh_endpoint(payload: RefreshRequest) -> dict:
    gw = get_supabase_gateway()
    if not gw.is_live:
        raise InvalidInputError("Session refresh is unavailable in local demo mode.")
    from fastapi import HTTPException
    try:
        res = auth_client().refresh_session(payload.refresh_token)
        if not res.session or not res.user:
            raise ValueError("Supabase returned no session")
    except Exception:
        raise HTTPException(401, "Session expired. Please sign in again.") from None
    return {
        "user_id": str(res.user.id),
        "email": res.user.email,
        "access_token": res.session.access_token,
        "refresh_token": res.session.refresh_token,
        "token_type": "bearer",
        "mode": "live",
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
def reset_password_endpoint(payload: ResetPasswordRequest, request: Request) -> dict:
    gw = get_supabase_gateway()
    if gw.is_live:
        redirect_origin = _auth_redirect_origin(request)
        if not redirect_origin:
            raise InvalidInputError("Configure PUBLIC_APP_URL for password reset redirects.")
        try:
            auth_client().reset_password_email(
                payload.email,
                {"redirect_to": redirect_origin + "/"},
            )
        except Exception:
            raise HTTPException(400, "Password reset email could not be requested. Try again later.") from None
        return {"status": "reset_email_requested", "mode": "live"}
    return {"status": "reset_email_requested", "mode": "demo_offline"}


@router.post("/api/auth/update-password", summary="Set a new password from a verified recovery session")
def update_password_endpoint(
    payload: UpdatePasswordRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    gateway = get_supabase_gateway()
    if not gateway.is_live:
        raise InvalidInputError("Password updates require live Supabase Auth.")
    try:
        gateway.raw_client.auth.admin.update_user_by_id(
            user.user_id,
            {"password": payload.password},
        )
    except Exception:
        raise HTTPException(400, "Password could not be updated. Request a new reset link.") from None
    return {"status": "password_updated"}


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
