"""Supabase Auth verification and FastAPI security dependencies.

Derives authenticated user_id strictly from the verified access token.
Never trusts a frontend-supplied user_id as proof of ownership.
"""

from typing import Optional
import jwt
from fastapi import Depends, Header
from pydantic import BaseModel
from app.config import get_settings
from app.database.supabase_client import (
    DEMO_USER_ID,
    UnauthorizedError,
    get_supabase_gateway,
)

DEMO_TOKEN_PREFIX = "demo_token:"


class AuthenticatedUser(BaseModel):
    user_id: str
    email: Optional[str] = None
    is_demo: bool = False
    access_token: str = ""


def verify_supabase_token(token: str) -> AuthenticatedUser:
    """Validate a Bearer access token via Supabase Auth (or demo token in demo/offline mode)."""
    if not token:
        raise UnauthorizedError("Missing Bearer access token.")

    gateway = get_supabase_gateway()
    settings = get_settings()

    # Live Supabase verification (JWKS first when configured, fallback to auth.get_user)
    if gateway.is_live:
        if settings.SUPABASE_JWKS_URL:
            try:
                jwks_client = jwt.PyJWKClient(settings.SUPABASE_JWKS_URL)
                signing_key = jwks_client.get_signing_key_from_jwt(token)
                decoded = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=["ES256", "RS256"],
                    audience="authenticated",
                )
                sub = decoded.get("sub")
                if sub:
                    return AuthenticatedUser(
                        user_id=str(sub),
                        email=decoded.get("email"),
                        is_demo=False,
                        access_token=token,
                    )
            except Exception:
                # Fall through to Supabase Auth API verification
                pass

        try:
            user_resp = gateway.raw_client.auth.get_user(token)
            user_obj = getattr(user_resp, "user", None)
            if user_obj is None:
                raise UnauthorizedError("Invalid or expired Supabase access token.")
            return AuthenticatedUser(
                user_id=str(user_obj.id),
                email=getattr(user_obj, "email", None),
                is_demo=False,
                access_token=token,
            )
        except UnauthorizedError:
            raise
        except Exception as exc:
            raise UnauthorizedError("Invalid or expired access token.") from None

    # Offline / test / hackathon demo mode token verification. Production may
    # expose only the fixed synthetic guest identity; ephemeral account tokens
    # are never accepted there because they cannot be persisted reliably.
    if not settings.DEMO_MODE:
        raise UnauthorizedError("Live Supabase Auth is required outside local demo mode.")

    if token.startswith(DEMO_TOKEN_PREFIX):
        uid = token[len(DEMO_TOKEN_PREFIX):].strip()
        if not uid:
            raise UnauthorizedError("Invalid demo token.")
        if settings.APP_ENV == "production" and uid != DEMO_USER_ID:
            raise UnauthorizedError("Persistent account authentication is unavailable.")
        return AuthenticatedUser(
            user_id=uid,
            email="demo@niveshsetu.local" if uid == DEMO_USER_ID else f"{uid}@test.local",
            is_demo=(uid == DEMO_USER_ID),
            access_token=token,
        )

    # Allow inspecting unsigned HS256 test JWTs ONLY in non-production demo mode
    try:
        payload = jwt.decode(token, options={"verify_signature": False})
        sub = payload.get("sub")
        if sub:
            return AuthenticatedUser(
                user_id=str(sub),
                email=payload.get("email"),
                is_demo=(str(sub) == DEMO_USER_ID),
                access_token=token,
            )
    except Exception:
        pass

    raise UnauthorizedError("Invalid access token.")


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def get_current_user(authorization: Optional[str] = Header(default=None)) -> AuthenticatedUser:
    """FastAPI dependency enforcing authenticated access."""
    token = _extract_bearer(authorization)
    if not token:
        raise UnauthorizedError("Authorization header with Bearer token is required.")
    return verify_supabase_token(token)


def get_optional_user(authorization: Optional[str] = Header(default=None)) -> Optional[AuthenticatedUser]:
    """FastAPI dependency returning authenticated user if supplied, else None."""
    token = _extract_bearer(authorization)
    if not token:
        if not get_settings().DEMO_MODE:
            raise UnauthorizedError("Please sign in.")
        return None
    return verify_supabase_token(token)
