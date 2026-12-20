# NiveshSetu AI — Backend API

> **Theme:** Money that grows, for people who have never invested.  
> **Tagline:** Experience investing before risking a single rupee.

A modular **FastAPI + SQLite + Deterministic Financial Engine** backend built for the Paytm Hackathon MVP. Designed for first-time investors, traditional FD/gold savers, salaried employees, small merchants, freelancers, and gig workers with irregular incomes.

---

## Core Design Principles

- **Deterministic Python Math (`Decimal` / paise precision):** Gemini never calculates financial numbers independently. All compounding, inflation, SIP, recovery, shortfall, tax, and statistical analytics are pure Python (`decimal`, `numpy`, `pandas`).
- **Strictly Non-Advisory & Virtual Only:** Zero real-money execution, zero payment processing, zero specific securities recommendations, and zero guaranteed-return claims.
- **No Forbidden Frameworks:** Built without RAG, vector databases, LangChain, custom ML training, CatBoost, XGBoost, or external financial APIs.
- **Out-of-the-Box Demo Mode:** Runs cleanly with `DEMO_MODE=true` using deterministic fallbacks when live Gemini or Sarvam AI keys are not supplied.
- **Safety & Privacy First:** Rejects actual OTPs, UPI PINs, CVVs, banking passwords, and card numbers (`422`), enforces explicit user consent (`400`), and flags notification-reported transactions as non-bank-verified records.

---

## Verified External AI Integrations

1. **Google Gemini (`google-genai` SDK)** — Structured JSON output via `response_schema` + plain-language educational explanations (`GEMINI_MODEL=gemini-helium` default).
2. **Sarvam AI (`httpx` REST client against `https://api.sarvam.ai`)** using `api-subscription-key` header:
   - Language Detection: `POST /text-lid`
   - Translation: `POST /translate` (`mayura:v1` default / `sarvam-translate:v1`)
   - Speech-to-Text: `POST /speech-to-text` (`saaras:v4` default, supports `codemix` for Hinglish)
   - Text-to-Speech: `POST /text-to-speech` (`bulbul:v3` default with speaker `shubh`)

---

## Setup Instructions

```bash
cd backend
python -m venv .venv

# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env
```

Configure `.env`:

```env
GEMINI_API_KEY=
GEMINI_MODEL=gemini-helium
SARVAM_API_KEY=
SARVAM_STT_MODEL=saaras:v4
SARVAM_TTS_MODEL=bulbul:v3
SARVAM_TRANSLATION_MODEL=mayura:v1
DATABASE_URL=sqlite:///./niveshsetu.db
DEMO_MODE=true
```

Run the API server:

```bash
uvicorn app.main:app --reload --port 8000
```

- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`
- **OpenAPI JSON:** `http://localhost:8000/openapi.json`
- **Health Check:** `http://localhost:8000/health`

Run the full test suite:

```bash
# From repo root or backend/
pytest backend/tests -v
```

---

## Project Structure

```text
backend/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models/db_models.py
│   ├── schemas/                  # Common envelope + 12 feature schemas
│   ├── routes/                   # 12 FastAPI router modules
│   ├── services/                 # 12 independent feature services
│   │   ├── fear_detection/
│   │   ├── financial_education/
│   │   ├── adaptive_learning/
│   │   ├── emergency_simulator/
│   │   ├── panic_simulator/
│   │   ├── parallel_lives/
│   │   ├── life_decision/
│   │   ├── scam_awareness/
│   │   ├── goal_planning/
│   │   ├── financial_insights/
│   │   ├── financial_assessment/
│   │   └── multilingual/
│   ├── ai/
│   │   ├── gemini_client.py
│   │   └── sarvam_client.py
│   ├── core/
│   │   ├── financial_calculations.py
│   │   ├── scenario_engine.py
│   │   ├── safety_rules.py
│   │   ├── data_loader.py
│   │   └── exceptions.py
│   └── data/                     # Reviewed starter JSON datasets
│       ├── financial_lessons.json         (17 lessons)
│       ├── financial_faqs.json            (10 FAQs)
│       ├── fear_categories.json           (9 categories)
│       ├── emergency_scenarios.json       (6 scenarios)
│       ├── life_scenarios.json            (12 virtual months)
│       ├── scam_scenarios.json            (8 fictional scenarios)
│       ├── assessment_questions.json      (25 questions, 5 formats)
│       ├── synthetic_profiles.json        (5 Indian personas)
│       └── synthetic_transactions.json    (multi-month INR logs)
├── tests/                        # Core, per-feature (01–12), and E2E tests
├── requirements.txt
├── .env.example
└── README.md
```

---

## API Endpoints Overview

Every feature endpoint returns the consistent `FeatureResponse` envelope (`feature`, `status`, `input_assumptions`, `calculated_results`, `educational_explanation`, `chart_data`, `available_actions`, `warnings`, `is_simulation`, `simulation_disclaimer`).

| # | Module | Endpoints |
|---|--------|-----------|
| 1 | Fear Detection | `POST /api/fear/detect` |
| 2 | Financial Education | `GET /api/education/topics`, `GET /api/education/lessons/{lesson_id}`, `POST /api/education/explain` |
| 3 | Adaptive Learning | `POST /api/learning/path`, `GET /api/learning/progress/{user_id}`, `POST /api/learning/complete`, `GET /api/learning/next/{user_id}` |
| 4 | Emergency Simulator | `GET /api/emergency/scenarios`, `POST /api/emergency/simulate`, `POST /api/emergency/compare` |
| 5 | Panic Simulator | `POST /api/panic/simulate`, `POST /api/panic/decision` |
| 6 | Parallel Lives | `POST /api/parallel/compare` |
| 7 | Life Decision Simulator | `POST /api/life/start`, `GET /api/life/state/{session_id}`, `POST /api/life/decision`, `GET /api/life/report/{session_id}` |
| 8 | Scam Awareness | `GET /api/scam/scenarios`, `POST /api/scam/analyse`, `POST /api/scam/decision` |
| 9 | Goal Planning | `POST /api/goals/simulate`, `POST /api/goals/compare` |
| 10 | Financial Insights | `POST /api/insights/analyse`, `GET /api/insights/summary/{user_id}` |
| 11 | Financial Assessment | `POST /api/assessment/start`, `POST /api/assessment/answer`, `GET /api/assessment/results/{session_id}` |
| 12 | Multilingual Companion | `POST /api/language/detect`, `POST /api/language/translate`, `POST /api/language/transcribe`, `POST /api/language/speak` |

---

## Central Gemini Agentic AI Companion (`app/ai/`)

All 12 independent financial education and simulation modules are orchestrated by a single Gemini function-calling companion using the official `google-genai` SDK and Sarvam AI multilingual pipeline (no RAG, no vector databases, no LangChain, no custom ML training):

```text
app/ai/
├── agent.py                 # Central NiveshSetuAgent multi-round tool loop & fallback
├── agent_orchestrator.py    # Backward-compatible wrapper delegating to NiveshSetuAgent
├── gemini_client.py         # google-genai SDK wrapper + generate_with_tools()
├── sarvam_client.py         # Verified Sarvam AI REST client (LID, translate, STT, TTS)
├── system_prompt.py         # 13 behavioral, safety & prompt-injection mandates
├── tool_registry.py         # 28 canonical tools + full allowlist with Pydantic schemas
├── tool_executor.py         # Timeouts, bounded retries, loop guard & secret redaction
├── conversation_manager.py  # SQLite session store mirrored to Supabase repositories
├── context_manager.py       # Authorised structured context builder (no vectors)
├── response_builder.py      # 11 typed XSS-safe UI component schemas & AgentChatResponse
├── safety_validator.py      # Credential blocker, injection isolation & output guardrails
└── language_pipeline.py     # en/hi/mr/hinglish pipeline skipping redundant translation
```

### Agent Configuration Environment Variables

```env
AGENT_MAX_TOOL_ROUNDS=5
AGENT_MAX_TOOL_CALLS_PER_TURN=8
AGENT_TOOL_TIMEOUT_SECONDS=15.0
AGENT_TOOL_MAX_RETRIES=1
GEMINI_TIMEOUT_SECONDS=25.0
```

### Central Agent API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/chat` | Multi-tool Gemini agent turn returning structured `AgentChatResponse` |
| `POST` | `/api/chat/stream` | SSE stream (`message_start`, `tool_started`, `tool_completed`, `text_delta`, `component`, `warning`, `message_complete`, `error`) |
| `POST` | `/api/chat/action` | Execute typed UI button/form/quiz/life-decision actions |
| `POST` | `/api/chat/voice` | Sarvam STT -> Agent -> Sarvam TTS -> private Storage signed URL |
| `GET` | `/api/chat/history/{conversation_id}` | Isolated SQLite conversation history, tool summaries & session state |
| `GET` | `/api/chat/conversations` | List authenticated user's conversations |
| `DELETE` | `/api/chat/conversations/{conversation_id}` | Delete conversation and its messages |
| `GET` | `/api/agent/capabilities` | Public list of tools, languages, component types & safety guardrails |
| `GET` | `/api/health` | Service & AI provider mode status (no secrets exposed) |

Example `POST /api/chat` request:

```json
{
  "message": "Mujhe mutual fund mein paisa lagane se darr lagta hai.",
  "language": "hinglish"
}
```

Example `POST /api/chat` response contract:

```json
{
  "conversation_id": "conv_abc123",
  "message_id": "msg_xyz789",
  "language": "hinglish",
  "intent": "fear_detection",
  "message": "...",
  "components": [
    { "type": "metric_card", "data": {} },
    { "type": "action_buttons", "data": {} }
  ],
  "tool_calls": [
    { "name": "detect_investment_fear", "status": "completed", "execution_time_ms": 12 }
  ],
  "suggested_questions": [],
  "warnings": [],
  "simulation": false
}
```

The 5 standalone dashboards (`/api/dashboards/*`) remain 100% independent of Gemini and Sarvam AI availability.

---

## MVP Scope & Known Limitations

- **Demo Mode Fallbacks:** When `DEMO_MODE=true` or API keys are blank, Gemini and Sarvam AI endpoints return clearly labelled deterministic demo outputs (e.g., silent valid WAV base64 for TTS, keyword-based fear classification, prefix-labelled demo translation). Set `DEMO_MODE=false` with valid API keys in `.env` for live AI calls.
- **No Production Authentication / RBAC:** `user_id` is passed directly for hackathon MVP simplicity. A production deployment would add OAuth2/JWT user auth, session ownership checks, and encrypted-at-rest storage.
- **No Live Account Aggregator / Bank Sync:** Financial Insights accepts synthetic personas, manually entered cashflow, or user-submitted JSON transactions. Notification-reported records are explicitly flagged as unverified.
- **No Real Payment or Investment Execution:** All portfolios, SIPs, goals, and life-simulator balances are strictly virtual.
