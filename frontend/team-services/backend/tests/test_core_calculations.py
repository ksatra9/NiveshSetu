"""Unit tests for deterministic financial calculations, safety rules, and JSON datasets."""

from decimal import Decimal
import pytest
from app.core.data_loader import load_json_dataset
from app.core.exceptions import ConsentRequiredError, InvalidInputError, SensitiveDataError
from app.core.financial_calculations import (
    adjust_for_inflation,
    apply_fee_and_hypothetical_tax,
    calculate_loss_amount_and_pct,
    deflate_to_present,
    estimate_months_to_goal,
    future_value_lumpsum,
    future_value_sip,
    inr_to_paise,
    paise_to_inr,
    recovery_gain_required_pct,
    required_monthly_sip,
)
from app.core.safety_rules import (
    check_no_sensitive_credentials,
    get_data_source_warnings,
    require_consent,
    sanitize_educational_text,
)


def test_paise_conversion_roundtrip():
    assert inr_to_paise("1234.56") == 123456
    assert paise_to_inr(123456) == Decimal("1234.56")


def test_future_value_lumpsum_and_zero_rate():
    assert future_value_lumpsum(10000, 0, 12) == Decimal("10000.00")
    fv = future_value_lumpsum(10000, 10, 12)
    assert Decimal("10999.00") <= fv <= Decimal("11001.00")


def test_future_value_sip_zero_and_positive():
    assert future_value_sip(5000, 0, 12) == Decimal("60000.00")
    fv = future_value_sip(5000, 12, 12)
    assert fv > Decimal("60000.00")


def test_inflation_adjust_and_deflate_roundtrip():
    future = adjust_for_inflation(100000, 6, 10)
    assert Decimal("179000") <= future <= Decimal("179200")
    present = deflate_to_present(future, 6, 10)
    assert Decimal("99995") <= present <= Decimal("100005")


def test_required_monthly_sip_and_completion():
    pmt = required_monthly_sip(120000, 0, 0, 12)
    assert pmt == Decimal("10000.00")
    assert required_monthly_sip(100000, 150000, 8, 24) == Decimal("0.00")
    assert estimate_months_to_goal(120000, 0, 10000, 0) == 12
    assert estimate_months_to_goal(100000, 100000, 0, 0) == 0


def test_loss_and_recovery_math():
    loss_amt, loss_pct = calculate_loss_amount_and_pct(100000, 70000)
    assert loss_amt == Decimal("30000.00")
    assert loss_pct == Decimal("30.00")
    assert recovery_gain_required_pct(20) == Decimal("25.00")
    assert recovery_gain_required_pct(50) == Decimal("100.00")
    with pytest.raises(InvalidInputError):
        recovery_gain_required_pct(100)


def test_apply_tax_only_on_positive_gain():
    tax, net, gain = apply_fee_and_hypothetical_tax(100000, 120000, 10)
    assert tax == Decimal("2000.00")
    assert net == Decimal("118000.00")
    assert gain == Decimal("18000.00")

    tax_loss, net_loss, gain_loss = apply_fee_and_hypothetical_tax(100000, 85000, 10)
    assert tax_loss == Decimal("0.00")
    assert net_loss == Decimal("85000.00")
    assert gain_loss == Decimal("-15000.00")


def test_safety_rules_credentials_allow_scam_descriptions():
    # Educational description MUST be allowed
    check_no_sensitive_credentials("A caller asked for my OTP to unlock my bank account.")
    # Actual credential values MUST be rejected
    with pytest.raises(SensitiveDataError):
        check_no_sensitive_credentials("My OTP is 482910")
    with pytest.raises(SensitiveDataError):
        check_no_sensitive_credentials("Please use UPI PIN: 1234")
    with pytest.raises(SensitiveDataError):
        check_no_sensitive_credentials("Here is my card 4111 2222 3333 4444")


def test_consent_and_sanitization():
    with pytest.raises(ConsentRequiredError):
        require_consent(False, "analysing transactions")
    require_consent(True, "analysing transactions")

    cleaned, warnings = sanitize_educational_text("This offers guaranteed high returns!")
    assert "guaranteed high returns" not in cleaned.lower()
    assert len(warnings) == 1
    assert any("NOT bank-verified" in w for w in get_data_source_warnings("notification_reported"))


def test_reviewed_json_datasets_integrity():
    fears = load_json_dataset("fear_categories.json")
    assert len(fears) == 10

    lessons = load_json_dataset("financial_lessons.json")
    assert len(lessons) == 17
    required_lesson_keys = {
        "lesson_id",
        "title",
        "difficulty",
        "learning_objective",
        "reviewed_explanation",
        "real_life_example",
        "interactive_activity",
        "related_simulation",
        "knowledge_assessment",
        "completion_criteria",
    }
    for lesson in lessons:
        assert required_lesson_keys.issubset(lesson.keys())

    faqs = load_json_dataset("financial_faqs.json")
    assert len(faqs) >= 10

    emergency_scenarios = load_json_dataset("emergency_scenarios.json")
    assert len(emergency_scenarios) == 7

    life_scenarios = load_json_dataset("life_scenarios.json")
    assert len(life_scenarios) == 12
    assert [s["month"] for s in life_scenarios] == list(range(1, 13))

    scam_scenarios = load_json_dataset("scam_scenarios.json")
    assert len(scam_scenarios) == 10
    for scam in scam_scenarios:
        assert "http://" not in scam["sample_message"]
        assert "https://" not in scam["sample_message"]

    questions = load_json_dataset("assessment_questions.json")
    assert len(questions) >= 25
    q_types = {q["type"] for q in questions}
    assert q_types == {"mcq", "scenario", "true_false", "calculation", "decision"}

    profiles = load_json_dataset("synthetic_profiles.json")
    assert len(profiles) >= 5

    txns = load_json_dataset("synthetic_transactions.json")
    assert "salaried_starter" in txns and len(txns["salaried_starter"]) >= 20
