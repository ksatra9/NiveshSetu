# Integration handoff

Start with npm.cmd run dev:all at the root. Use http://127.0.0.1:5173/ and select My money. The HTTP API runs on http://127.0.0.1:8000. No other frontend or agent port is required.

The landing page, practice lessons, historical data and existing NiveshSetu dashboard shell are served in one Vite build. Selecting My money loads the routed shell with its own styles. frontend/src/api.ts is the workspace client. backend/app/routes/workspace.py assembles the signed-in profile, transactions, virtual holdings, lessons, simulations, goals and SIP history. The frontend uses the backend readiness score. Historical learning, personal budget previews and illustrative investment changes retain separate labels. All payment operations are virtual.

One Gemini orchestrator uses the validated registry and bounded tool loop. Structured results use React components. The companion supports conversation selection, search within the latest 100 threads, renaming, deletion, cursor history, retries, action cards and speech. The streaming endpoint buffers generation and then emits chunks. Stopping the client may leave a completed response in history. Reload before resubmitting.

## Remaining limitations

- Supabase data tables are unavailable through the configured REST API. Review project selection, exposed schemas, grants and deployment with the project owner. 019_virtual_purchase.sql and the consolidated schema are local only. No remote migration, push or deployment was attempted.
- Demo users share one synthetic identity. A browser refresh keeps the session and server history. Restarting clears the in-memory store. Do not enter real financial data. Production requires Supabase Auth and a verified database. Access tokens currently require signing in again after expiry.
- Existing assessment ordering uses a local SQLite session alongside Supabase answer records. Live mode reads conversations from Supabase. Cross-process assessment continuation and the live RPCs require staging verification.
- Primary dashboard flows were exercised. Some extended simulations, interactions, every language combination and live AI tool selection for every prompt remain unverified. The root learning rubric and standalone historical practice remain educational sandboxes. The dashboard twin preview is a simplified cash-flow model distinct from the agent's multi-timeline emergency service.
- Purchases match on day, merchant, amount and category. Two identical purchases on the same day are treated as retries. The workspace displays up to 500 recent transactions. No bank, Paytm or Android notification feed is connected.
- Credentials previously pasted in chat should be rotated. Keep new values exclusively in the ignored server environment. Do not share its contents.

See [audit](INTEGRATION_AUDIT.md), [API](API_CONTRACT.md), [test evidence](TEST_REPORT.md), [feature status](FEATURE_INTEGRATION_MATRIX.md), [deployment](DEPLOYMENT.md) and [demo](../DEMO.md).

## File inventory relative to 4e10e70

A indicates a new tracked file, M an edit and R a move. The ignored local environment is excluded.

```text
M	DEMO.md
M	README.md
M	backend/.env.example
M	backend/app/ai/agent.py
M	backend/app/ai/context_manager.py
M	backend/app/ai/conversation_manager.py
M	backend/app/ai/gemini_client.py
M	backend/app/ai/response_builder.py
M	backend/app/ai/safety_validator.py
M	backend/app/ai/sarvam_client.py
M	backend/app/ai/tool_registry.py
M	backend/app/config.py
M	backend/app/database/auth.py
M	backend/app/database/repositories/adaptive_sip_repository.py
M	backend/app/database/repositories/assessment_repository.py
M	backend/app/database/repositories/message_repository.py
M	backend/app/database/repositories/transaction_repository.py
M	backend/app/database/supabase_client.py
M	backend/app/main.py
R096	backend/app.py	backend/app/market.py
M	backend/app/routes/assessment.py
M	backend/app/routes/auth.py
M	backend/app/routes/chat.py
M	backend/app/routes/insights.py
M	backend/app/routes/learning.py
M	backend/app/routes/multilingual.py
A	backend/app/routes/workspace.py
M	backend/app/schemas/dashboards.py
M	backend/app/services/dashboards/service.py
M	backend/app/services/financial_assessment/service.py
M	backend/app/services/financial_assessment/tools.py
M	backend/requirements.txt
M	backend/sarvam_first_call.py
A	backend/scripts/check_integration.py
M	backend/tests/test_chatbot_history_and_agent.py
M	backend/tests/test_dashboards_persistence.py
M	backend/tests/test_feature_11_assessment.py
M	backend/tests/test_supabase_schema_sql.py
A	backend/tests/test_workspace.py
A	docs/API_CONTRACT.md
A	docs/DEPLOYMENT.md
A	docs/FEATURE_INTEGRATION_MATRIX.md
A	docs/FINAL_INTEGRATION_REPORT.md
A	docs/INTEGRATION_AUDIT.md
A	docs/TEST_REPORT.md
M	frontend/src/Chat.tsx
M	frontend/src/Dashboards.tsx
M	frontend/src/Readiness.tsx
A	frontend/src/Results.tsx
A	frontend/src/Session.tsx
A	frontend/src/Voice.tsx
A	frontend/src/api.ts
M	frontend/src/conversation.css
M	frontend/src/crisis/Simulator.tsx
M	frontend/src/demo.ts
M	frontend/src/journey/Pages.tsx
M	frontend/src/main.tsx
M	frontend/src/math.ts
M	frontend/src/ui.tsx
M	frontend/tests/math.test.mjs
M	package-lock.json
M	package.json
A	scripts/start.mjs
M	src/App.tsx
M	src/main.tsx
A	src/practice.tsx
A	supabase/migrations/019_virtual_purchase.sql
M	supabase/schema.sql
A	tests/acceptance.json
M	tests/practice.spec.ts
M	tests/test_intelligence.py
A	tests/voice.mjs
A	tests/workspace.mjs
M	vite.config.ts
```
