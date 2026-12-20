"""Financial safety guardrails, credential rejection, consent, and disclaimers."""

import re
from app.core.exceptions import ConsentRequiredError, SensitiveDataError

STANDARD_DISCLAIMERS = {
    "virtual_only": "All investments and balances in NiveshSetu AI are virtual. No real money moves.",
    "no_guarantee": "Mutual funds, equity markets, and gold do NOT provide guaranteed returns.",
    "no_securities_advice": (
        "NiveshSetu AI provides financial education only and does not recommend specific stocks, "
        "funds, or securities to buy or sell."
    ),
    "notification_unverified": (
        "Notification-reported transactions are NOT bank-verified records. Verify balances directly "
        "with your official bank statement or passbook."
    ),
    "uncalibrated_confidence": (
        "The confidence score is an uncalibrated AI model estimate and should be treated as guidance only."
    ),
    "completion_vs_readiness": (
        "Completing educational lessons does NOT guarantee actual financial readiness. Always review "
        "real emergency reserves, debt obligations, and income stability."
    ),
}

# Patterns that detect ACTUAL sensitive credential values being pasted/submitted
# while allowing educational descriptions such as "someone asked for my OTP".
_SENSITIVE_VALUE_PATTERNS = [
    (
        re.compile(
            r"\b(?:my\s+)?otp\s*(?:is|=|:|-)\s*\d{4,8}\b",
            re.IGNORECASE,
        ),
        "OTP value",
    ),
    (
        re.compile(
            r"\b(?:my\s+)?(?:upi\s*pin|mpin|atm\s*pin|debit\s*pin|tpin)\s*(?:is|=|:|-)?\s*\d{4,6}\b",
            re.IGNORECASE,
        ),
        "UPI/ATM PIN value",
    ),
    (
        re.compile(
            r"\b(?:banking\s+)?password\s*(?:is|=|:)\s*\S{4,}\b",
            re.IGNORECASE,
        ),
        "banking password",
    ),
    (
        re.compile(
            r"\bcvv\s*(?:is|=|:)?\s*\d{3,4}\b",
            re.IGNORECASE,
        ),
        "card CVV",
    ),
    (
        re.compile(
            r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
        ),
        "16-digit card number",
    ),
]

_PROHIBITED_ADVICE_PATTERNS = [
    (
        re.compile(r"\bguaranteed\s+(?:high\s+)?returns?\b", re.IGNORECASE),
        "potential (non-guaranteed) returns",
    ),
    (
        re.compile(r"\brisk[-\s]?free\s+mutual\s+funds?\b", re.IGNORECASE),
        "market-linked mutual funds (carry risk)",
    ),
    (
        re.compile(r"\bdefinitely\s+buy\s+[A-Z]{2,12}\b"),
        "research diversified options before investing",
    ),
]


def check_no_sensitive_credentials(text: str) -> None:
    """Raise SensitiveDataError if text contains actual OTPs, PINs, CVVs, passwords, or card numbers."""
    if not text:
        return
    for pattern, label in _SENSITIVE_VALUE_PATTERNS:
        if pattern.search(text):
            raise SensitiveDataError(
                f"Detected a possible {label}. Never share OTPs, UPI PINs, CVVs, passwords, "
                "or card numbers with NiveshSetu AI or anyone else.",
                details={"detected_type": label},
            )


def require_consent(consent_given: bool, purpose: str = "processing financial data") -> None:
    """Enforce explicit user consent before processing personal financial data."""
    if not consent_given:
        raise ConsentRequiredError(
            f"Explicit user consent is required before {purpose}. "
            "Set consent_given=true only after user approval.",
            details={"purpose": purpose},
        )


def sanitize_educational_text(text: str) -> tuple[str, list[str]]:
    """Replace prohibited investment-guarantee phrasing and report warnings."""
    cleaned = text
    warnings: list[str] = []
    for pattern, replacement in _PROHIBITED_ADVICE_PATTERNS:
        if pattern.search(cleaned):
            cleaned = pattern.sub(replacement, cleaned)
            warnings.append(
                f"Safety filter adjusted prohibited phrasing to maintain non-advisory educational standards."
            )
    return cleaned, warnings


def get_data_source_warnings(data_source: str) -> list[str]:
    """Return mandatory warnings based on transaction data provenance."""
    warnings: list[str] = []
    if data_source == "notification_reported":
        warnings.append(STANDARD_DISCLAIMERS["notification_unverified"])
    elif data_source == "synthetic":
        warnings.append("Using synthetic demonstration data for educational illustration only.")
    return warnings
