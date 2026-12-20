"""Unit, API, value preservation, error fallback, and Gemini tool tests for Feature 12 — Multilingual."""

import json
import httpx
from app.ai.sarvam_client import SarvamClient
from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway
from app.schemas.common import build_response
from app.services.multilingual import (
    detect_language,
    execute_multilingual_tool,
    generate_speech,
    get_multilingual_tool_declarations,
    localise_financial_response,
    preserve_financial_values,
    process_multilingual_message,
    speech_to_text,
    text_to_speech,
    transcribe_audio,
    translate_text,
)


def test_sarvam_client_verified_endpoints_and_headers():
    captured: list[tuple[str, str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append((request.method, str(request.url), dict(request.headers)))
        if request.url.path == "/text-lid":
            return httpx.Response(200, json={"request_id": "r1", "language_code": "hi-IN", "script_code": "Latn"})
        if request.url.path == "/translate":
            body = json.loads(request.content.decode())
            assert body["model"] == "mayura:v1"
            return httpx.Response(200, json={"request_id": "r2", "translated_text": "नमस्ते SIP निवेश 10%", "source_language_code": "en-IN"})
        if request.url.path == "/speech-to-text":
            return httpx.Response(200, json={"request_id": "r3", "transcript": "Mera SIP plan", "language_code": "hi-IN"})
        if request.url.path == "/text-to-speech":
            return httpx.Response(200, json={"request_id": "r4", "audios": ["BASE64WAV=="]})
        return httpx.Response(404)

    mock_http = httpx.Client(transport=httpx.MockTransport(handler))
    sarvam = SarvamClient(api_key="sarvam-test-key", stt_model="saaras:v4", tts_model="bulbul:v3", translation_model="mayura:v1", demo_mode=False, http_client=mock_http)

    assert detect_language("Mera SIP kaise start karu?", sarvam_client=sarvam).calculated_results["detected_language"] == "hinglish"
    assert translate_text("Hello SIP 10%", source_language="en", target_language="hi", sarvam_client=sarvam).calculated_results["value_preservation_check"]["values_preserved"] is True
    assert transcribe_audio(b"fakewav", "test.wav", "audio/wav", language="hinglish", sarvam_client=sarvam).calculated_results["output_mode"] == "codemix"
    assert generate_speech("नमस्कार", language="mr", sarvam_client=sarvam).calculated_results["audios"] == ["BASE64WAV=="]
    for _, _, headers in captured:
        assert headers.get("api-subscription-key") == "sarvam-test-key"


def test_preserve_financial_values_and_hinglish(mock_gemini, demo_sarvam):
    chk = preserve_financial_values("Invest INR 5,000 SIP at 10% for emergency fund", "Emergency fund ke liye INR 5,000 SIP at 10% samjhein")
    assert chk["values_preserved"] is True
    assert "SIP" in chk["preserved_financial_terms"]

    res = translate_text("Start an emergency fund before your SIP to beat inflation.", target_language="hinglish", sarvam_client=demo_sarvam, gemini_client=mock_gemini)
    assert "SIP" in res.calculated_results["preserved_financial_terms"]

    base = build_response(feature="goal_planning", input_assumptions={"target": 100000}, calculated_results={"required_monthly_contribution": 4521.5}, educational_explanation="You need INR 4521.50 per month.", warnings=["Returns are not guaranteed."])
    localised = localise_financial_response(base, "hi", sarvam_client=demo_sarvam)
    assert localised["calculated_results"]["required_monthly_contribution"] == 4521.5
    assert "[Demo Hindi]" in localised["educational_explanation"]


def test_multilingual_endpoints_fallbacks_and_tools(client, mock_gemini, demo_sarvam):
    gw = SupabaseGateway(force_in_memory=True)
    set_supabase_gateway(gw)
    try:
        sup = client.get("/api/language/supported")
        assert sup.status_code == 200
        assert sup.json()["data"]["total_languages"] == 4
        assert len(sup.json()["components"]) == 7

        assert client.post("/api/language/detect", json={"text": "माझे पैसे कसे गुंतवणूक करू?"}).json()["data"]["detected_language"] == "mr"
        assert client.post("/api/language/translate", json={"text": "Emergency fund is important before SIP.", "target_language": "hinglish"}).json()["data"]["style"] == "code-mixed-hinglish"

        bad_fmt = client.post("/api/language/transcribe", files={"file": ("bad.txt", b"hello", "text/plain")})
        assert bad_fmt.status_code == 400

        stt = client.post("/api/language/transcribe", files={"file": ("sample.wav", b"RIFF0000WAVE", "audio/wav")}, data={"language": "hi", "mode": "transcribe"})
        assert stt.status_code == 200
        assert stt.json()["data"]["transcript"]

        sp = client.post("/api/language/speak", json={"text": "Welcome to NiveshSetu AI", "language": "hi"})
        assert sp.status_code == 200
        assert sp.json()["data"]["audios"]

        proc = process_multilingual_message("Start INR 2000 SIP", target_language="hinglish", sarvam_client=demo_sarvam, gemini_client=mock_gemini)
        assert proc.feature == "multilingual"

        assert {d.name for d in get_multilingual_tool_declarations()} == {"detect_language", "translate_financial_text", "process_multilingual_message"}
        tout = execute_multilingual_tool("detect_language", user_id=DEMO_USER_ID, arguments={"text": "Hello"}, sarvam_client=demo_sarvam)
        assert tout["feature"] == "multilingual"

        # Graceful TTS fallback on unexpected error
        class FailingSarvam:
            def text_to_speech(self, *a, **k):
                raise RuntimeError("network down")

        fb = text_to_speech("Hello", sarvam_client=FailingSarvam())  # type: ignore[arg-type]
        assert fb.status == "partial"
        assert fb.data["provider_mode"] == "error_fallback"
        assert speech_to_text(b"RIFF", "a.wav", "audio/wav", sarvam_client=FailingSarvam()).status == "partial"  # type: ignore[arg-type]
    finally:
        set_supabase_gateway(None)
