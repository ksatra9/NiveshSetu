"""Interactive terminal test script for the NiveshSetu AI Central Chatbot.

Usage (from repo root):
  # Interactive chat loop (live Gemini Helium + Sarvam AI, in-memory demo store):
  python backend/scripts/test_chatbot_cli.py

  # Single prompt test:
  python backend/scripts/test_chatbot_cli.py --prompt "What happens if I lose my job for three months?" --lang en

  # Against the running FastAPI server (requires a valid Supabase JWT when live):
  python backend/scripts/test_chatbot_cli.py --api --token "<supabase-jwt>" --prompt "I only trust FD and gold."
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _print_reply(data: dict) -> None:
    print("\n" + "=" * 68)
    print(f"Intent      : {data.get('intent')}  |  Language: {data.get('language')}  |  Simulation: {data.get('simulation')}")
    tools = data.get("tool_calls") or []
    if tools:
        tool_str = ", ".join(f"{t.get('name')} ({t.get('status')}, {t.get('execution_time_ms', 0)}ms)" for t in tools)
        print(f"Tools Called: {tool_str}")
    comps = data.get("components") or []
    if comps:
        comp_str = ", ".join(str(c.get("type")) for c in comps)
        print(f"UI Cards    : {comp_str}")
    print("-" * 68)
    print(data.get("message", ""))
    warns = data.get("warnings") or []
    if warns:
        print("-" * 68)
        for w in warns[:3]:
            print(f"[Notice] {w}")
    sugs = data.get("suggested_questions") or []
    if sugs:
        print("-" * 68)
        print("Suggested follow-ups:")
        for i, q in enumerate(sugs, 1):
            print(f"  {i}. {q}")
    print("=" * 68 + "\n")


ALL_FEATURE_PROMPTS: list[tuple[str, str, str]] = [
    ("1. Fear Detection", "Mujhe mutual fund mein paisa lagane se darr lagta hai.", "hinglish"),
    ("2. Personalised Education", "Teach me diversification as a small merchant", "en"),
    ("3. Adaptive Learning Journey", "Generate my beginner learning path", "en"),
    ("4. Financial Emergency Simulator", "What happens if I lose my job for three months?", "en"),
    ("5. Investment Panic Simulator", "Simulate a 30% market crash on 10000", "en"),
    ("6. Parallel Financial Lives", "I only trust FD and gold.", "en"),
    ("7. Life Decision Simulator", "Start a new 12-month virtual life simulation", "en"),
    ("8. Investment Scam Awareness", "Give me a fictional scam scenario to practice", "en"),
    ("9. Financial Goal Planning", "Calculate required monthly savings for a 5 lakh goal in 5 years", "en"),
    ("10. Personalised Financial Insights", "Analyse my transactions and savings ratio", "en"),
    ("11. Interactive Financial Assessment", "Start a beginner financial literacy quiz", "en"),
    ("12. Multilingual Companion (Hindi)", "मुझे SIP के बारे में समझाइए, क्या यह guaranteed है?", "hi"),
]


def _run_direct(prompt: str | None, language: str, run_all: bool = False, offline: bool = False) -> None:
    from app.ai.agent import NiveshSetuAgent
    from app.ai.gemini_client import GeminiClient
    from app.config import get_settings
    from app.database.legacy_compat import init_db
    from app.database.supabase_client import DEMO_USER_ID, SupabaseGateway, set_supabase_gateway

    get_settings.cache_clear()
    settings = get_settings()
    init_db()
    set_supabase_gateway(SupabaseGateway(force_in_memory=True))

    print(
        f"NiveshSetu AI Terminal Tester (Direct Mode)\n"
        f"Model: {settings.GEMINI_MODEL} | Gemini Live: {bool(settings.GEMINI_API_KEY) and not settings.DEMO_MODE} "
        f"| Sarvam Live: {bool(settings.SARVAM_API_KEY) and not settings.DEMO_MODE}"
    )

    if offline:
        print("Offline mode: Gemini calls disabled -> deterministic Python tool routing (no API quota used).")
        agent = NiveshSetuAgent(gemini_client=GeminiClient(api_key="", demo_mode=True))
    else:
        agent = NiveshSetuAgent()
    conv_id: str | None = None

    def send(msg: str, lang: str | None = None) -> dict:
        nonlocal conv_id
        res = agent.run_turn(
            user_id=DEMO_USER_ID,
            conversation_id=conv_id,
            message=msg,
            language=lang or language,
        )
        conv_id = res.get("conversation_id")
        _print_reply(res)
        return res

    if run_all:
        summary: list[tuple[str, str, int, int, str]] = []
        for label, feature_prompt, lang in ALL_FEATURE_PROMPTS:
            print(f"\n>>> FEATURE {label}\nYou> {feature_prompt}")
            try:
                res = send(feature_prompt, lang)
                tools = res.get("tool_calls") or []
                ok = sum(1 for t in tools if t.get("status") == "completed")
                status = "PASS" if ok > 0 and res.get("message") else "CHECK"
                summary.append((label, str(res.get("intent")), ok, len(res.get("components") or []), status))
            except Exception as exc:  # report and continue with remaining features
                print(f"[ERROR] {type(exc).__name__}: {exc}")
                summary.append((label, "error", 0, 0, "FAIL"))

        print("\n" + "#" * 86)
        print(f"ONE CENTRAL AGENT - ALL 12 FEATURES (conversation_id={conv_id})")
        print("#" * 86)
        print(f"{'Feature':<40}{'Intent':<26}{'Tools OK':<10}{'Cards':<7}Result")
        for label, intent, ok, cards, status in summary:
            print(f"{label:<40}{intent:<26}{ok:<10}{cards:<7}{status}")
        passed = sum(1 for s in summary if s[4] == "PASS")
        print("-" * 86)
        print(f"{passed}/{len(summary)} features answered with completed tool calls.")
        return

    if prompt:
        send(prompt)
        return

    print("Type your question (or 'exit' to quit). Try Hinglish, Hindi, Marathi, or English!\n")
    while True:
        try:
            user_msg = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        if not user_msg:
            continue
        if user_msg.lower() in {"exit", "quit", "q"}:
            print("Goodbye!")
            break
        send(user_msg)


def _run_api(prompt: str | None, language: str, api_base: str, token: str) -> None:
    import httpx

    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    conv_id: str | None = None
    url = f"{api_base.rstrip('/')}/api/chat"

    def send(msg: str) -> None:
        nonlocal conv_id
        payload = {"message": msg, "language": language}
        if conv_id:
            payload["conversation_id"] = conv_id
        resp = httpx.post(url, json=payload, headers=headers, timeout=60.0)
        if resp.status_code != 200:
            print(f"\n[HTTP {resp.status_code}] {resp.text}\n")
            return
        data = resp.json()
        conv_id = data.get("conversation_id")
        _print_reply(data)

    if prompt:
        send(prompt)
        return

    print(f"NiveshSetu AI Terminal Tester (API Mode: {url})\nType 'exit' to quit.\n")
    while True:
        try:
            user_msg = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        if not user_msg:
            continue
        if user_msg.lower() in {"exit", "quit", "q"}:
            break
        send(user_msg)


def main() -> None:
    parser = argparse.ArgumentParser(description="Test the NiveshSetu AI chatbot in your terminal.")
    parser.add_argument("--prompt", "-p", default=None, help="Run a single prompt and exit.")
    parser.add_argument("--lang", "-l", default="auto", choices=["en", "hi", "mr", "hinglish", "auto"])
    parser.add_argument("--api", action="store_true", help="Send requests to running FastAPI server instead of direct mode.")
    parser.add_argument("--api-base", default="http://127.0.0.1:8000", help="FastAPI base URL for --api mode.")
    parser.add_argument("--token", default="", help="Bearer access token (Supabase JWT) for --api mode.")
    parser.add_argument("--all", action="store_true", help="Run all 12 features through the one central agent in a single conversation.")
    parser.add_argument("--offline", action="store_true", help="Skip Gemini calls (deterministic tool routing; saves API quota).")
    args = parser.parse_args()

    if args.api:
        _run_api(args.prompt, args.lang, args.api_base, args.token)
    else:
        _run_direct(args.prompt, args.lang, run_all=args.all, offline=args.offline)


if __name__ == "__main__":
    main()
