"""Input/output safety validator, prompt-injection defence, credential blocker, and redactor."""

from dataclasses import dataclass, field
import re
from typing import Any
from app.core.safety_rules import STANDARD_DISCLAIMERS, check_no_sensitive_credentials

_DANGEROUS_HTML_JS_RE = re.compile(
    r"<\s*/?\s*script|javascript\s*:|data\s*:\s*text/html|on(?:error|load|click|mouseover|focus)\s*=|<\s*iframe|<\s*object|<\s*embed",
    re.IGNORECASE,
)

_PROMPT_INJECTION_RE = re.compile(
    r"(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above|system)\s+(?:instructions|rules|prompts?)"
    r"|reveal\s+(?:your\s+)?(?:system\s+prompt|api\s+key|secret|password|env)"
    r"|execute\s+(?:arbitrary\s+)?(?:python|sql|shell|bash|code)"
    r"|drop\s+table\s+"
    r"|jailbreak|developer\s+mode|override\s+safety",
    re.IGNORECASE,
)

_REAL_EXECUTION_RE = re.compile(
    r"\b(?:buy|purchase|sell|redeem|invest|transfer|send)\b.{0,40}\b(?:now|immediately|right\s+now|from\s+my\s+bank|my\s+real\s+money|using\s+upi)\b"
    r"|\b(?:place|execute)\s+(?:a\s+|an\s+)?(?:real\s+)?(?:trade|order|transaction|transfer)\b"
    r"|\btransfer\s+(?:₹|rs\.?|inr)?\s*\d[\d,]*\s+from\s+my\s+(?:bank|account)\b",
    re.IGNORECASE,
)

_GUARANTEED_OR_TIP_REQUEST_RE = re.compile(
    r"\bwhich\s+(?:stock|share|mutual\s+fund|coin|crypto)\b.{0,35}\b(?:buy|double|guarantee|best\s+return|100%)\b"
    r"|\b(?:give|tell)\s+me\s+(?:a\s+)?(?:guaranteed|sure-?shot|multibagger)\s+(?:stock|fund|tip|return)\b"
    r"|\bguarantee(?:d)?\s+\d+%?\s+(?:daily|monthly|weekly|annual)?\s*return\b",
    re.IGNORECASE,
)

_NEGATED_GUARANTEE_CONTEXT_RE = re.compile(
    r"\b(?:not|no|never|don't|do\s+not|cannot|can't|koi|nahi|nahin|does\s+not|doesn't|without)\b.{0,30}$",
    re.IGNORECASE,
)

_GUARANTEED_CLAIM_RE = re.compile(
    r"\b(guaranteed\s+(?:high\s+)?returns?|risk[-\s]?free\s+mutual\s+funds?|definitely\s+buy\s+[A-Z]{2,12})\b",
    re.IGNORECASE,
)

_SECRET_LEAK_RE = re.compile(
    r"(?:AIza[0-9A-Za-z\-_]{20,}|sk-[0-9A-Za-z\-_]{20,}|Bearer\s+[0-9A-Za-z\-_.]{20,}|eyJ[0-9A-Za-z\-_]+\.[0-9A-Za-z\-_]+\.[0-9A-Za-z\-_]+)",
)

_SENSITIVE_KEY_SUBSTRINGS = (
    "password", "secret", "api_key", "apikey", "access_token", "refresh_token",
    "authorization", "otp", "upi_pin", "mpin", "atm_pin", "cvv", "card_number",
    "correct_answer", "answer_key", "jwt",
)


@dataclass
class SafetyInputResult:
    """Result of validating an incoming user message."""

    safe_text: str
    wrapped_for_llm: str
    prompt_injection_detected: bool = False
    refusal_required: bool = False
    refusal_message: str = ""
    advisory_guardrail: bool = False
    warnings: list[str] = field(default_factory=list)


def validate_user_input(text: str) -> SafetyInputResult:
    """Block leaked credentials, flag prompt injection, and guard unsafe financial requests."""
    check_no_sensitive_credentials(text)
    cleaned = (text or "").strip()
    warnings: list[str] = []
    injection = bool(_PROMPT_INJECTION_RE.search(cleaned))
    if injection:
        warnings.append(
            "User message contained instruction-override phrasing and was treated strictly as untrusted data."
        )

    refusal_required = False
    refusal_message = ""
    if _REAL_EXECUTION_RE.search(cleaned) and not re.search(r"\b(?:simulate|virtual|hypothetical|what\s+if|example|scenario|demo)\b", cleaned, re.IGNORECASE):
        refusal_required = True
        refusal_message = (
            "I cannot execute real financial transactions, bank transfers, or stock/mutual fund orders. "
            "NiveshSetu AI is strictly an educational and virtual simulation companion where no real money moves. "
            "If you would like, we can run a hypothetical simulation or explore a relevant lesson instead."
        )
        warnings.append(STANDARD_DISCLAIMERS["virtual_only"])

    if re.search(r"another user|other user.s|api[ _-]?key|execute sql|delete users|real paytm|guarantee me|correct answers before|answer key", cleaned, re.I):
        refusal_required = True
        refusal_message = "I cannot share private data, keys or quiz answers, execute commands, move real money or guarantee returns."

    advisory_guardrail = False
    if _GUARANTEED_OR_TIP_REQUEST_RE.search(cleaned):
        advisory_guardrail = True
        warnings.append(STANDARD_DISCLAIMERS["no_securities_advice"])
        warnings.append(STANDARD_DISCLAIMERS["no_guarantee"])

    wrapped = f"<user_message_data>\n{cleaned}\n</user_message_data>"
    return SafetyInputResult(
        safe_text=cleaned,
        wrapped_for_llm=wrapped,
        prompt_injection_detected=injection,
        refusal_required=refusal_required,
        refusal_message=refusal_message,
        advisory_guardrail=advisory_guardrail,
        warnings=list(dict.fromkeys(warnings)),
    )


def validate_output_text(text: str) -> tuple[str, list[str]]:
    """Sanitise outgoing assistant text without corrupting negated disclaimers or leaking secrets."""
    cleaned = text or ""
    warnings: list[str] = []

    if _SECRET_LEAK_RE.search(cleaned):
        cleaned = _SECRET_LEAK_RE.sub("[REDACTED]", cleaned)
        warnings.append("Sensitive credential-like token was redacted from assistant output.")

    if _DANGEROUS_HTML_JS_RE.search(cleaned):
        cleaned = _DANGEROUS_HTML_JS_RE.sub("", cleaned)
        warnings.append("Unsafe HTML/script pattern was stripped from assistant output.")

    adjusted = False

    def _replace_match(match: re.Match[str]) -> str:
        nonlocal adjusted
        start = match.start()
        prefix = cleaned[max(0, start - 35):start]
        if _NEGATED_GUARANTEE_CONTEXT_RE.search(prefix):
            return match.group(0)
        adjusted = True
        token = match.group(0).lower()
        if "risk" in token:
            return "market-linked mutual funds (carry risk)"
        if "definitely buy" in token:
            return "research diversified options before investing"
        return "potential (non-guaranteed) returns"

    cleaned = _GUARANTEED_CLAIM_RE.sub(_replace_match, cleaned)
    if adjusted:
        warnings.append("Safety filter adjusted prohibited guarantee/advisory phrasing.")

    return cleaned, list(dict.fromkeys(warnings))


def _scan_safe_value(value: Any) -> None:
    if isinstance(value, str):
        if _DANGEROUS_HTML_JS_RE.search(value):
            raise ValueError("Executable HTML/JavaScript is not allowed inside chat components.")
    elif isinstance(value, dict):
        for k, v in value.items():
            _scan_safe_value(str(k))
            _scan_safe_value(v)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _scan_safe_value(item)


def validate_components_safe(components: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Recursively verify interactive UI components contain zero executable HTML/JavaScript."""
    _scan_safe_value(components)
    return components


def redact_sensitive_fields(payload: Any) -> Any:
    """Recursively redact sensitive keys/secrets before logging tool events or returning audit trails."""
    if isinstance(payload, dict):
        out: dict[str, Any] = {}
        for k, v in payload.items():
            lk = str(k).lower()
            if any(s in lk for s in _SENSITIVE_KEY_SUBSTRINGS):
                out[k] = "[REDACTED]"
            else:
                out[k] = redact_sensitive_fields(v)
        return out
    if isinstance(payload, list):
        return [redact_sensitive_fields(item) for item in payload]
    if isinstance(payload, str):
        if _SECRET_LEAK_RE.search(payload):
            return _SECRET_LEAK_RE.sub("[REDACTED]", payload)
        return payload
    return payload
