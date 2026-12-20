# Feature integration matrix

Backend PASS covers deterministic tests. Frontend PASS means the primary screen or interaction was exercised in Chromium. Database refers to the remote project. All end-to-end results remain partial until live storage and ownership can be verified. Full AI tool calls use /api/chat/stream and /api/chat/action. The table lists related direct routes relative to /api. Services are under backend/app/services, routes under backend/app/routes and screens under frontend/src.

| Feature | Backend | Database | Frontend | Test result | Routes | Tool | Tables | Screen | Service or evidence |
|---|---|---|---|---|---|---|---|---|---|
| Financial Readiness | PASS | BLOCKED | PASS | PARTIAL | dashboards/readiness | get_financial_readiness | financial_profiles, financial_readiness_history | Readiness | dashboards · Score matched chat |
| Financial Digital Twin | PASS | BLOCKED | PASS | PARTIAL | dashboards/digital-twin, workspace/scenario | get_simulation_history | simulations | Dashboards.Twin | dashboards · Three-month shock saved. Projection is separate |
| Shadow Investment | PASS | BLOCKED | PASS | PARTIAL | dashboards/shadow-wallet | get_virtual_portfolio | transactions, virtual_wallets, virtual_investments, virtual_wallet_ledger | Dashboards.Shadow | dashboards · Round-up and deduplication |
| Adaptive SIP | PASS | BLOCKED | PASS | PARTIAL | dashboards/adaptive-sip | get_adaptive_sip_plan | adaptive_sip_plans, adaptive_sip_history | Dashboards.Sip | dashboards · Reserve and low surplus tested |
| Financial Analytics | PASS | BLOCKED | PASS | PARTIAL | dashboards/analytics, workspace | get_financial_analytics | transactions, financial_analytics_snapshots | Dashboards.Analytics | dashboards · Recorded categories and trends |
| Fear Detection | PASS | BLOCKED | PARTIAL | PARTIAL | fear/detect | detect_investment_fear | investment_fears | Chat | fear_detection |
| Financial Education | PASS | BLOCKED | PARTIAL | PARTIAL | education/explain | get_financial_lesson | financial_lessons | Chat | financial_education |
| Adaptive Learning | PASS | BLOCKED | PARTIAL | PARTIAL | learning/path | generate_learning_path | learning_paths, learning_progress | Chat, journey/Pages | adaptive_learning |
| Emergency Simulator | PASS | BLOCKED | PARTIAL | PARTIAL | emergency/simulate | simulate_job_loss | simulations | Chat | emergency_simulator |
| Panic Simulator | PASS | BLOCKED | PASS | PARTIAL | panic/simulate | simulate_market_crash | simulations | Chat | panic_simulator |
| Parallel Financial Lives | PASS | BLOCKED | PARTIAL | PARTIAL | parallel/compare | compare_parallel_lives | simulations | Chat | parallel_lives |
| Life Decision Simulator | PASS | BLOCKED | PARTIAL | PARTIAL | life/start | start_life_simulation | life_simulation_sessions, life_simulation_decisions | Chat | life_decision |
| Scam Awareness | PASS | BLOCKED | PARTIAL | PARTIAL | scam/analyse | analyse_suspicious_message | scam_scenarios, scam_attempts | Chat | scam_awareness |
| Financial Goal Planning | PASS | BLOCKED | PARTIAL | PARTIAL | goals/simulate | calculate_required_contribution | financial_goals, simulations | Chat, Readiness | goal_planning |
| Financial Insights | PASS | BLOCKED | PARTIAL | PARTIAL | insights/analyse | analyse_transactions | transactions, financial_insights | Chat | financial_insights |
| Financial Assessment | PASS | BLOCKED | PASS | PARTIAL | assessment/start | generate_assessment, evaluate_answer | assessment_questions, assessment_sessions, assessment_answers | Chat, Results | financial_assessment |
| Multilingual Companion | PASS | BLOCKED | PARTIAL | PARTIAL | workspace/listen, workspace/speak | process_multilingual_message | chat_messages | Chat, Voice | multilingual |
| Authentication | PARTIAL | BLOCKED | PARTIAL | PARTIAL | auth/login, auth/demo | — | profiles, auth.users | Session | Synthetic only |
| Chat History | PASS | BLOCKED | PARTIAL | PARTIAL | conversations, chat/stream, chat/action | — | conversations, chat_messages, agent_tool_calls | Chat | Browser reload tested |
