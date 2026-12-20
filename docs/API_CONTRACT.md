# API contract

The root Vite proxy forwards /api to FastAPI on loopback port 8000. /docs provides the interactive OpenAPI request and response schemas. Protected requests use Authorization Bearer with the access token from /api/auth/login or /api/auth/demo. Never send a user ID in place of a token. Sign out using POST /api/auth/logout and discard the local session. Login expires with the token.

- GET /api/workspace returns profile, financial, readiness, goals, wallet, sip, transactions, reading and simulations. PUT accepts name, goal, target, months, financial and optional transaction_consent. Amounts are INR. The client converts transaction previews to integer paise.
- POST /api/workspace/scenario accepts loss and drop in percent, cost, amount and duration in months. Only a hypothetical snapshot is written.
- POST /api/chat/stream accepts message, language, conversation_id and client_message_id. The server emits buffered SSE events including text_delta and message_complete. The final JSON includes message, components, tool_calls, warnings and suggested_questions. Reuse the same client_message_id within the conversation on retry. Stop cancels the browser stream only.
- POST /api/chat/action accepts conversation_id, client_message_id, action_type and action_payload. Historical controls are read-only. Messages are ordered by sequence_number. Fetch older messages with cursor_seq and limit.
- POST /api/workspace/listen takes multipart file and language. The limit is 5 MB. POST /api/workspace/speak takes text and language and returns base64 audio. Languages are en, hi, mr and hinglish.
- Invalid requests can return 400 or 422. Ownership errors return 401, 403 or 404. Duplicate actions can return 409. AI and database failures can return 5xx. A configured flag is not a connectivity test.

## Registered routes

| Method | Path | Operation |
|---|---|---|
| GET | /health | Health Check |
| GET | /api/health | Detailed backend & AI service health without secrets |
| GET | /api/health/ready | Readiness |
| POST | /api/auth/demo | Demo Session |
| POST | /api/auth/signup | Sign up via Supabase Auth |
| POST | /api/auth/login | Log in via Supabase Auth |
| POST | /api/auth/logout | Log out current session |
| POST | /api/auth/reset-password | Trigger Supabase Auth password reset email |
| GET | /api/auth/me | Return authenticated user derived strictly from token |
| GET | /api/profile | Get authenticated user's profile |
| PATCH | /api/profile | Update user-editable profile fields |
| POST | /api/profile/onboarding | Complete user onboarding |
| POST | /api/profile/consent | Grant or revoke financial data consent |
| DELETE | /api/profile/data | Delete all user-owned application data |
| GET | /api/financial-profile | Get authenticated user's financial profile |
| PUT | /api/financial-profile | Upsert authenticated user's financial profile |
| GET | /api/dashboards/readiness | Dashboard 1: Financial Readiness Engine (no AI required) |
| POST | /api/dashboards/digital-twin | Dashboard 2: Financial Digital Twin projection (no AI required) |
| GET | /api/dashboards/shadow-wallet | Dashboard 3: Shadow Investment Engine overview (no AI required) |
| POST | /api/dashboards/shadow-wallet/deposit | Credit virtual educational funds to shadow wallet |
| POST | /api/dashboards/shadow-wallet/invest | Execute a virtual investment using synthetic prices |
| GET | /api/dashboards/adaptive-sip | Dashboard 4: Adaptive SIP Engine overview (no AI required) |
| POST | /api/dashboards/adaptive-sip/plan | Create/update adaptive virtual SIP plan |
| POST | /api/dashboards/adaptive-sip/compute | Compute and persist monthly adaptive virtual SIP |
| GET | /api/dashboards/analytics | Dashboard 5: Financial Analytics Dashboard (no AI required) |
| POST | /api/dashboards/analytics/transactions | Ingest deduplicated transactions & credit virtual round-ups |
| POST | /api/conversations | Create a new persistent conversation |
| GET | /api/conversations | List user conversations ordered by latest activity |
| GET | /api/conversations/{conversation_id} | Get conversation details and tool audit trail |
| PATCH | /api/conversations/{conversation_id} | Rename, archive, or update conversation |
| DELETE | /api/conversations/{conversation_id} | Delete a conversation and its messages |
| GET | /api/conversations/{conversation_id}/messages | Cursor-paginated conversation message history |
| POST | /api/chat | Send a message to the central Gemini tool-calling agent |
| POST | /api/chat/stream | Stream assistant reply and structured agent events over SSE |
| POST | /api/chat/action | Handle an interactive card button or form action inside chat |
| POST | /api/chat/voice | Upload audio, run Sarvam STT -> Agent -> Sarvam TTS, store privately |
| GET | /api/chat/history/{conversation_id} | Get isolated SQLite conversation history and session state |
| GET | /api/chat/conversations | List authenticated user's agent conversations |
| DELETE | /api/chat/conversations/{conversation_id} | Delete an authenticated user's agent conversation |
| GET | /api/agent/capabilities | List public agent capabilities, tools, languages, and guardrails |
| POST | /api/fear/detect | Detect investment fears, build chatbot components, and map learning activities |
| GET | /api/fear/history | Retrieve authenticated user's persisted investment fear detection history |
| GET | /api/fear/categories | List all 10 reviewed investment fear categories and their feature mappings |
| GET | /api/education/topics | List all 17 financial education topics |
| GET | /api/education/lessons/{lesson_id} | Fetch a structured lesson (optionally personalised with Python examples & Gemini) |
| POST | /api/education/explain | Explain a financial concept grounded in starter lessons, Python math, and Gemini |
| POST | /api/education/personalise | Personalise a lesson across all 10 learner inputs with deterministic Python calculations |
| POST | /api/learning/path | Generate rule-based adaptive learning path |
| GET | /api/learning/progress | Get authenticated user's learning progress & completion report |
| GET | /api/learning/progress/{user_id} | Get stored learning progress for a user (legacy demo route) |
| POST | /api/learning/complete | Record lesson quiz score, apply progression rules, and persist progress |
| GET | /api/learning/next | Resume or select the next prerequisite-ready lesson for authenticated user |
| GET | /api/learning/next/{user_id} | Select the next highest-priority lesson (legacy demo route) |
| POST | /api/learning/adapt | Adapt learning difficulty and revision plan using configurable rule thresholds |
| GET | /api/emergency/scenarios | List all 7 supported emergency scenarios |
| GET | /api/emergency/history | List authenticated user's emergency simulations |
| POST | /api/emergency/simulate | Run 3-timeline deterministic emergency simulation |
| POST | /api/emergency/compare | Compare multiple emergency scenarios side by side |
| GET | /api/panic/history | List authenticated user's panic simulations |
| POST | /api/panic/simulate | Simulate a hypothetical 10%–50% market decline |
| POST | /api/panic/decision | Evaluate a virtual investor decision across 5 market paths |
| POST | /api/panic/compare | Compare selling, holding, and adding capital across 5 paths |
| GET | /api/parallel/history | List authenticated user's parallel lives simulations |
| POST | /api/parallel/compare | Compare Cash, FD, Gold, and Mutual Funds across scenarios |
| POST | /api/parallel/scenarios | Compare return scenarios with optional seeded Monte Carlo |
| POST | /api/life/start | Start a new 12-month virtual financial life |
| GET | /api/life/state/{session_id} | Get current virtual financial life state |
| POST | /api/life/decision | Submit a monthly decision (idempotent atomic update) |
| GET | /api/life/report/{session_id} | Generate annual financial resilience report |
| POST | /api/life/restart | Restart a 12-month life simulation cleanly |
| GET | /api/scam/scenarios | List all 10 fictional scam awareness scenarios (answer keys hidden) |
| GET | /api/scam/history | Retrieve authenticated user's scam awareness attempts & score |
| POST | /api/scam/analyse | Analyse suspicious offer text for educational red flags |
| POST | /api/scam/decision | Evaluate learner response to a fictional scam scenario |
| POST | /api/goals | Create a saved financial goal (auth required) |
| GET | /api/goals | List authenticated user's saved financial goals |
| POST | /api/goals/simulate | Simulate inflation-adjusted financial goal plan |
| POST | /api/goals/compare | Compare contribution and hypothetical return alternatives |
| PATCH | /api/goals/{goal_id} | Update an owned financial goal |
| DELETE | /api/goals/{goal_id} | Delete an owned financial goal |
| POST | /api/insights/analyse | Analyse consented transactions with NumPy/Pandas statistics |
| GET | /api/insights/summary | Get authenticated user's latest insight summary |
| GET | /api/insights/history | List authenticated user's insight history |
| GET | /api/insights/categories | Get authenticated user's spending category breakdown |
| GET | /api/insights/summary/{user_id} | Get latest stored insights summary (legacy demo route) |
| GET | /api/assessment/history | List authenticated user's assessment sessions |
| POST | /api/assessment/start | Start balanced multi-format financial assessment |
| POST | /api/assessment/answer | Submit and deterministically grade one answer (no duplicates) |
| GET | /api/assessment/results/{session_id} | Get topic-wise assessment results and recommendations |
| GET | /api/assessment/{session_id} | Get assessment session status and next unanswered question |
| GET | /api/language/supported | List supported languages and configured Sarvam models |
| POST | /api/language/detect | Detect language and script (English, Hindi, Marathi, Hinglish) |
| POST | /api/language/translate | Translate financial text while preserving terminology and numbers |
| POST | /api/language/transcribe | Transcribe voice question via Sarvam AI STT |
| POST | /api/language/speak | Synthesise speech via Sarvam AI TTS |
| POST | /api/language/process | Process multilingual message with value preservation |
| GET | /api/workspace | Workspace |
| PUT | /api/workspace | Update |
| POST | /api/workspace/listen | Listen |
| POST | /api/workspace/speak | Speak |
| POST | /api/workspace/scenario | Save Scenario |
| PUT | /api/workspace/reading | Save Reading |
| GET | /api/market/overview | Overview |
| GET | /api/market/historical | Historical |
| GET | /api/crises | Crises |
| GET | /api/crises/{crisis_id} | Crisis |
| POST | /api/crises/simulate | Simulate Route |
| POST | /api/financial-impact/analyse | Impact Route |
| GET | /api/mutual-funds/schemes | Schemes |
| GET | /api/mutual-funds/nav-history | Nav History |
| GET | /api/economy/indicators | Indicators |
| GET | /api/news | News |
| GET | /api/data-status | Status |
| POST | /api/ai/ask-your-money | Explain |
| POST | /api/ai/explain | Explain |

## Tool allowlist

analyse_suspicious_message, analyse_transactions, apply_financial_decision, apply_life_decision, calculate_goal_cost, calculate_required_contribution, compare_emergency_scenarios, compare_goal_scenarios, compare_parallel_lives, create_financial_goal, detect_investment_fear, detect_language, evaluate_answer, evaluate_panic_decision, evaluate_scam_decision, explain_financial_concept, generate_assessment, generate_financial_insights, generate_learning_path, get_active_simulation, get_adaptive_sip_plan, get_assessment_progress, get_assessment_results, get_financial_analytics, get_financial_faq, get_financial_goals, get_financial_insights, get_financial_lesson, get_financial_profile, get_financial_readiness, get_insights_summary, get_investment_fears, get_learning_progress, get_life_simulation_report, get_recent_transactions, get_scam_scenario, get_simulation_history, get_virtual_portfolio, personalise_financial_lesson, personalise_lesson, process_multilingual_message, save_assessment_answer, save_financial_goal, save_financial_insight, save_investment_fear, save_learning_progress, save_life_simulation_decision, save_simulation_result, select_next_lesson, simulate_financial_emergency, simulate_goal_plan, simulate_inflation, simulate_job_loss, simulate_market_crash, simulate_market_paths, simulate_medical_emergency, simulate_return_scenarios, simulate_salary_reduction, start_financial_assessment, start_life_simulation, submit_assessment_answer, translate_financial_text
