"""Minimal first-call verification script for Sarvam AI (Multilingual AI Financial Companion)."""

import os
from pathlib import Path
from dotenv import load_dotenv
from sarvamai import SarvamAI

load_dotenv(Path(__file__).resolve().parent / ".env")

api_key = os.environ.get("SARVAM_API_KEY", "").strip()
if not api_key:
    raise SystemExit("SARVAM_API_KEY is missing in backend/.env")

client = SarvamAI(api_subscription_key=api_key)

response = client.text.translate(
    input="Build an emergency fund before starting your SIP.",
    source_language_code="en-IN",
    target_language_code="hi-IN",
    model=os.environ.get("SARVAM_TRANSLATION_MODEL", "mayura:v1"),
)

print("Translated text:", response.translated_text)
