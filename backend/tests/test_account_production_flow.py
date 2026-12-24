"""Account settings and onboarding contracts exercised against isolated storage."""

from types import SimpleNamespace

from app.config import get_settings
from app.routes import auth as auth_routes


def test_account_profile_settings_accept_supported_languages_and_theme(client):
    headers = {"Authorization": "Bearer demo_token:settings-user"}
    response = client.patch(
        "/api/profile",
        headers=headers,
        json={"preferred_language": "gu", "theme_preference": "dark"},
    )

    assert response.status_code == 200
    assert response.json()["profile"]["preferred_language"] == "gu"
    assert response.json()["profile"]["theme_preference"] == "dark"


def test_saving_first_financial_profile_completes_onboarding(client):
    headers = {"Authorization": "Bearer demo_token:onboarding-user"}
    response = client.put(
        "/api/workspace",
        headers=headers,
        json={
            "name": "New Learner",
            "goal": "Emergency fund",
            "target": 100000,
            "months": 12,
            "transaction_consent": False,
            "financial": {
                "monthly_income": 50000,
                "monthly_essential_expenses": 25000,
                "monthly_discretionary_expenses": 10000,
                "monthly_emi": 0,
                "total_debt": 0,
                "emergency_fund": 50000,
                "cash_savings": 0,
                "fd_value": 0,
                "gold_value": 0,
                "mutual_fund_value": 0,
                "monthly_sip": 0,
                "income_type": "salaried",
                "risk_tolerance": "conservative",
                "data_source": "manual_entry",
            },
        },
    )

    assert response.status_code == 200
    profile = client.get("/api/profile", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["profile"]["onboarding_completed"] is True


def test_resend_confirmation_uses_the_allowed_public_origin(client, monkeypatch):
    sent = []

    class FakeAuth:
        def resend(self, payload):
            sent.append(payload)

    monkeypatch.setattr(auth_routes, "get_supabase_gateway", lambda: SimpleNamespace(is_live=True))
    monkeypatch.setattr(auth_routes, "auth_client", lambda: FakeAuth())
    settings = get_settings()
    monkeypatch.setattr(settings, "ALLOWED_ORIGINS", "https://niveshsetu-ai.vercel.app")
    monkeypatch.setattr(settings, "PUBLIC_APP_URL", "")
    monkeypatch.setattr(settings, "APP_ENV", "production")

    response = client.post(
        "/api/auth/resend-confirmation",
        headers={"Origin": "https://niveshsetu-ai.vercel.app"},
        json={"email": "learner@example.com"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "verification_email_requested", "mode": "live"}
    assert sent == [{
        "type": "signup",
        "email": "learner@example.com",
        "options": {"email_redirect_to": "https://niveshsetu-ai.vercel.app/"},
    }]


def test_signup_redirects_email_verification_back_to_the_public_app(client, monkeypatch):
    captured = []

    class FakeAuth:
        def sign_up(self, payload):
            captured.append(payload)
            return SimpleNamespace(user=None, session=None)

    monkeypatch.setattr(auth_routes, "get_supabase_gateway", lambda: SimpleNamespace(is_live=True))
    monkeypatch.setattr(auth_routes, "auth_client", lambda: FakeAuth())
    settings = get_settings()
    monkeypatch.setattr(settings, "ALLOWED_ORIGINS", "http://localhost:3000")
    monkeypatch.setattr(settings, "PUBLIC_APP_URL", "")
    monkeypatch.setattr(settings, "APP_ENV", "production")

    response = client.post(
        "/api/auth/signup",
        headers={"Origin": "https://niveshsetu-ai.vercel.app"},
        json={
            "email": "learner@example.com",
            "password": "safe-password-123",
            "full_name": "Learner",
        },
    )

    assert response.status_code == 200
    assert captured[0]["options"]["email_redirect_to"] == "https://niveshsetu-ai.vercel.app/"


def test_resend_confirmation_ignores_untrusted_origin_and_uses_production_domain(client, monkeypatch):
    sent = []

    class FakeAuth:
        def resend(self, payload):
            sent.append(payload)

    monkeypatch.setattr(auth_routes, "get_supabase_gateway", lambda: SimpleNamespace(is_live=True))
    monkeypatch.setattr(auth_routes, "auth_client", lambda: FakeAuth())
    settings = get_settings()
    monkeypatch.setattr(settings, "ALLOWED_ORIGINS", "http://localhost:3000")
    monkeypatch.setattr(settings, "PUBLIC_APP_URL", "")
    monkeypatch.setattr(settings, "APP_ENV", "production")

    response = client.post(
        "/api/auth/resend-confirmation",
        headers={"Origin": "https://untrusted.example"},
        json={"email": "learner@example.com"},
    )

    assert response.status_code == 200
    assert sent[0]["options"]["email_redirect_to"] == "https://niveshsetu-ai.vercel.app/"


def test_resend_confirmation_accepts_only_the_canonical_deployment_when_env_is_missing(client, monkeypatch):
    sent = []

    class FakeAuth:
        def resend(self, payload):
            sent.append(payload)

    monkeypatch.setattr(auth_routes, "get_supabase_gateway", lambda: SimpleNamespace(is_live=True))
    monkeypatch.setattr(auth_routes, "auth_client", lambda: FakeAuth())
    settings = get_settings()
    monkeypatch.setattr(settings, "ALLOWED_ORIGINS", "http://localhost:3000")
    monkeypatch.setattr(settings, "PUBLIC_APP_URL", "")
    monkeypatch.setattr(settings, "APP_ENV", "production")

    response = client.post(
        "/api/auth/resend-confirmation",
        headers={"Origin": "https://niveshsetu-ai.vercel.app"},
        json={"email": "learner@example.com"},
    )

    assert response.status_code == 200
    assert sent[0]["options"]["email_redirect_to"] == "https://niveshsetu-ai.vercel.app/"


def test_signup_explains_supabase_default_smtp_restriction_without_leaking_provider_error(client, monkeypatch):
    class FakeAuth:
        def sign_up(self, _payload):
            raise RuntimeError("Email address not authorized by provider internals")

    monkeypatch.setattr(auth_routes, "get_supabase_gateway", lambda: SimpleNamespace(is_live=True))
    monkeypatch.setattr(auth_routes, "auth_client", lambda: FakeAuth())

    response = client.post(
        "/api/auth/signup",
        json={"email": "learner@example.com", "password": "safe-password-123", "full_name": "Learner"},
    )

    assert response.status_code == 503
    assert "custom SMTP" in response.json()["detail"]
    assert "provider internals" not in response.json()["detail"]


def test_login_points_unverified_users_to_email_verification(client, monkeypatch):
    class FakeAuth:
        def sign_in_with_password(self, _payload):
            raise RuntimeError("Email not confirmed")

    monkeypatch.setattr(auth_routes, "get_supabase_gateway", lambda: SimpleNamespace(is_live=True))
    monkeypatch.setattr(auth_routes, "auth_client", lambda: FakeAuth())

    response = client.post(
        "/api/auth/login",
        json={"email": "learner@example.com", "password": "safe-password-123"},
    )

    assert response.status_code == 403
    assert "Email verification is required" in response.json()["detail"]
