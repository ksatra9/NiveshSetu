"""Account settings and onboarding contracts exercised against isolated storage."""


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
