-- Safe, idempotent permission repair for a project bootstrapped with
-- niveshsetu_safe_bootstrap.sql before backend service_role grants were added.
-- This only grants table privileges. It does not create, alter, or delete data,
-- and it does not disable RLS or change the existing authenticated-user policies.
-- The service_role key must remain server-side; FastAPI verifies the user's
-- Supabase JWT and scopes repository operations to that user's ID.

BEGIN;

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    public.profiles,
    public.financial_profiles,
    public.conversations,
    public.chat_messages,
    public.investment_fears,
    public.learning_paths,
    public.learning_progress,
    public.simulations,
    public.life_simulation_sessions,
    public.life_simulation_decisions,
    public.scam_attempts,
    public.financial_goals,
    public.financial_insights,
    public.assessment_sessions,
    public.assessment_answers,
    public.transactions,
    public.agent_tool_calls,
    public.financial_readiness_history,
    public.virtual_wallets,
    public.virtual_investments,
    public.virtual_wallet_ledger,
    public.adaptive_sip_plans,
    public.adaptive_sip_history,
    public.financial_analytics_snapshots
TO service_role;

GRANT SELECT ON TABLE
    public.financial_lessons,
    public.scam_scenarios,
    public.assessment_questions,
    public.scam_scenarios_public,
    public.assessment_questions_public
TO service_role;

COMMIT;
