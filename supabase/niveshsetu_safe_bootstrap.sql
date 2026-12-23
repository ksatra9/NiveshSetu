-- =============================================================================

-- NiveshSetu AI — reviewed safe bootstrap for a NEW Supabase project.
-- One-time SQL Editor migration. Do not run alongside the individual 001..020 files.
-- Contains no DROP/TRUNCATE or migration-time DELETE statements.
-- User-data deletion is defined as an explicitly callable, owner-scoped function only.

-- =============================================================================

BEGIN;


-- Source section: 001_profiles.sql <<<<<

-- Migration 001: Extensions and Table 1 (profiles)
-- Passwordless user profile linked strictly to Supabase auth.users.

-- Refuse to run over any existing NiveshSetu application tables. This is a
-- fresh-project bootstrap; it is intentionally not a repair/upgrade migration.
DO $$
DECLARE
    existing_tables TEXT[];
BEGIN
    SELECT array_agg(t.table_name ORDER BY t.table_name)
      INTO existing_tables
      FROM information_schema.tables AS t
     WHERE t.table_schema = 'public'
       AND t.table_type = 'BASE TABLE'
       AND t.table_name = ANY (ARRAY[
         'profiles', 'financial_profiles', 'conversations', 'chat_messages',
         'financial_lessons', 'investment_fears', 'learning_paths', 'learning_progress',
         'simulations', 'life_simulation_sessions', 'life_simulation_decisions',
         'scam_scenarios', 'scam_attempts', 'financial_goals', 'financial_insights',
         'assessment_questions', 'assessment_sessions', 'assessment_answers',
         'transactions', 'agent_tool_calls', 'financial_readiness_history',
         'virtual_wallets', 'virtual_investments', 'virtual_wallet_ledger',
         'adaptive_sip_plans', 'adaptive_sip_history', 'financial_analytics_snapshots'
       ]);
    IF existing_tables IS NOT NULL THEN
        RAISE EXCEPTION 'NiveshSetu tables already exist (%). Stop and prepare an upgrade migration instead.', existing_tables;
    END IF;
END;
$$;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name TEXT,
    age INTEGER CHECK (age IS NULL OR (age >= 13 AND age <= 120)),
    occupation TEXT,
    preferred_language TEXT NOT NULL DEFAULT 'en'
        CHECK (preferred_language IN ('en', 'hi', 'mr', 'hinglish')),
    investment_experience TEXT NOT NULL DEFAULT 'beginner'
        CHECK (investment_experience IN ('beginner', 'intermediate', 'advanced')),
    investment_preference TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    financial_data_consent BOOLEAN NOT NULL DEFAULT FALSE,
    consent_updated_at TIMESTAMPTZ,
    is_demo_user BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE public.profiles IS 'User profile preferences linked to auth.users; never stores passwords.';
COMMENT ON COLUMN public.profiles.is_demo_user IS 'Server-controlled flag identifying synthetic demo accounts.';


-- Source section: 002_financial_profiles.sql <<<<<

-- Migration 002: Table 2 (financial_profiles)
-- Stores user-entered baseline financial facts separately from virtual holdings.
-- Note: cash_savings explicitly EXCLUDES the separately recorded emergency_fund.

CREATE TABLE IF NOT EXISTS public.financial_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    monthly_income NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (monthly_income >= 0),
    monthly_essential_expenses NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (monthly_essential_expenses >= 0),
    monthly_discretionary_expenses NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (monthly_discretionary_expenses >= 0),
    monthly_emi NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (monthly_emi >= 0),
    total_debt NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (total_debt >= 0),
    emergency_fund NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (emergency_fund >= 0),
    cash_savings NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (cash_savings >= 0),
    fd_value NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (fd_value >= 0),
    gold_value NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (gold_value >= 0),
    mutual_fund_value NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (mutual_fund_value >= 0),
    monthly_sip NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (monthly_sip >= 0),
    income_type TEXT NOT NULL DEFAULT 'salaried'
        CHECK (income_type IN ('salaried', 'irregular', 'merchant', 'freelancer', 'other')),
    risk_tolerance TEXT NOT NULL DEFAULT 'conservative'
        CHECK (risk_tolerance IN ('conservative', 'moderate', 'growth')),
    data_source TEXT NOT NULL DEFAULT 'manual_entry'
        CHECK (data_source IN ('manual_entry', 'consented_statement', 'synthetic')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.financial_profiles ENABLE ROW LEVEL SECURITY;

COMMENT ON COLUMN public.financial_profiles.cash_savings IS 'Liquid non-emergency cash; excludes emergency_fund to avoid double counting.';


-- Source section: 003_chat_history.sql <<<<<

-- Migration 003: Tables 17 (conversations) and 18 (chat_messages)
-- Persistent ChatGPT-style conversation history without RAG or vector embeddings.

CREATE TABLE IF NOT EXISTS public.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'New Conversation',
    language TEXT NOT NULL DEFAULT 'en'
        CHECK (language IN ('en', 'hi', 'mr', 'hinglish')),
    active_feature TEXT,
    context_summary TEXT,
    session_context JSONB NOT NULL DEFAULT '{}'::JSONB
        CHECK (jsonb_typeof(session_context) = 'object'),
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_conversations_id_user UNIQUE (id, user_id)
);
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    sequence_number BIGINT NOT NULL CHECK (sequence_number > 0),
    client_message_id UUID,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'tool')),
    content TEXT NOT NULL DEFAULT '',
    message_type TEXT NOT NULL DEFAULT 'text'
        CHECK (message_type IN ('text', 'voice', 'interactive', 'simulation', 'assessment')),
    language TEXT NOT NULL DEFAULT 'en'
        CHECK (language IN ('en', 'hi', 'mr', 'hinglish')),
    original_text TEXT,
    translated_text TEXT,
    audio_storage_path TEXT,
    components JSONB NOT NULL DEFAULT '[]'::JSONB
        CHECK (
            jsonb_typeof(components) = 'array'
            AND components::TEXT !~* '<\s*script'
            AND components::TEXT !~* 'javascript\s*:'
        ),
    suggested_questions JSONB NOT NULL DEFAULT '[]'::JSONB
        CHECK (jsonb_typeof(suggested_questions) = 'array'),
    warnings JSONB NOT NULL DEFAULT '[]'::JSONB
        CHECK (jsonb_typeof(warnings) = 'array'),
    feature_type TEXT,
    model_name TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB
        CHECK (jsonb_typeof(metadata) = 'object'),
    status TEXT NOT NULL DEFAULT 'completed'
        CHECK (status IN ('pending', 'streaming', 'completed', 'failed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_chat_messages_conv_seq UNIQUE (conversation_id, sequence_number)
);
ALTER TABLE public.chat_messages ENABLE ROW LEVEL SECURITY;

CREATE UNIQUE INDEX IF NOT EXISTS uq_chat_messages_conv_client_msg
    ON public.chat_messages (conversation_id, client_message_id)
    WHERE client_message_id IS NOT NULL;

COMMENT ON COLUMN public.chat_messages.audio_storage_path IS 'Private Supabase Storage path only; never store raw audio base64 in PostgreSQL.';


-- Source section: 004_financial_education.sql <<<<<

-- Migration 004: Table 4 (financial_lessons) and Table 3 (investment_fears)
-- Starter lessons remain is_reviewed = FALSE until approved by a qualified reviewer.

CREATE TABLE IF NOT EXISTS public.financial_lessons (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lesson_code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    description TEXT NOT NULL,
    content JSONB NOT NULL DEFAULT '{}'::JSONB CHECK (jsonb_typeof(content) = 'object'),
    learning_objectives TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    real_life_example TEXT,
    related_simulation TEXT,
    estimated_minutes INTEGER NOT NULL DEFAULT 5 CHECK (estimated_minutes > 0 AND estimated_minutes <= 180),
    is_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
    content_version INTEGER NOT NULL DEFAULT 1 CHECK (content_version >= 1),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.financial_lessons ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.investment_fears (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    primary_fear TEXT NOT NULL CHECK (
        primary_fear IN (
            'fear_of_losing_money',
            'lack_of_knowledge',
            'traditional_savings_preference',
            'fear_of_fraud',
            'insufficient_savings',
            'irregular_income',
            'liquidity_concern',
            'previous_negative_experience',
            'financial_complexity',
            'fear_of_market_volatility'
        )
    ),
    secondary_fears TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    confidence_score NUMERIC(5,4) NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
    ai_explanation TEXT,
    knowledge_gaps TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    suggested_lessons JSONB NOT NULL DEFAULT '[]'::JSONB,
    suggested_simulations JSONB NOT NULL DEFAULT '[]'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.investment_fears ENABLE ROW LEVEL SECURITY;

COMMENT ON COLUMN public.investment_fears.confidence_score IS 'Uncalibrated AI model estimate (0..1), NOT a validated psychological measurement.';


-- Source section: 005_learning_progress.sql <<<<<

-- Migration 005: Table 5 (learning_paths) and Table 6 (learning_progress)

CREATE TABLE IF NOT EXISTS public.learning_paths (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    path_title TEXT NOT NULL,
    knowledge_level TEXT NOT NULL CHECK (knowledge_level IN ('beginner', 'intermediate', 'advanced')),
    ordered_lesson_ids UUID[] NOT NULL DEFAULT ARRAY[]::UUID[],
    current_lesson_id UUID REFERENCES public.financial_lessons(id) ON DELETE SET NULL,
    learning_objectives JSONB NOT NULL DEFAULT '[]'::JSONB,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'archived')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_learning_paths_id_user UNIQUE (id, user_id)
);
ALTER TABLE public.learning_paths ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.learning_progress (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    learning_path_id UUID NOT NULL,
    lesson_id UUID NOT NULL REFERENCES public.financial_lessons(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'not_started'
        CHECK (status IN ('not_started', 'in_progress', 'completed')),
    completion_percentage INTEGER NOT NULL DEFAULT 0
        CHECK (completion_percentage >= 0 AND completion_percentage <= 100),
    assessment_score NUMERIC(5,2)
        CHECK (assessment_score IS NULL OR (assessment_score >= 0 AND assessment_score <= 100)),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    knowledge_gaps TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_lp_path_owner FOREIGN KEY (learning_path_id, user_id)
        REFERENCES public.learning_paths(id, user_id) ON DELETE CASCADE,
    CONSTRAINT uq_learning_progress_path_lesson UNIQUE (learning_path_id, lesson_id)
);
ALTER TABLE public.learning_progress ENABLE ROW LEVEL SECURITY;


-- Source section: 006_simulations.sql <<<<<

-- Migration 006: Table 7 (simulations)
-- Unified reproducible store for all deterministic Python simulation engines,
-- including Financial Digital Twin (financial_time_machine).

CREATE TABLE IF NOT EXISTS public.simulations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    simulation_type TEXT NOT NULL CHECK (
        simulation_type IN (
            'financial_emergency',
            'investment_panic',
            'parallel_financial_lives',
            'goal_planning',
            'inflation',
            'compounding',
            'liquidity',
            'adaptive_sip',
            'market_recovery',
            'financial_time_machine'
        )
    ),
    scenario_type TEXT,
    title TEXT NOT NULL,
    input_parameters JSONB NOT NULL DEFAULT '{}'::JSONB,
    financial_profile_snapshot JSONB NOT NULL DEFAULT '{}'::JSONB,
    simulation_results JSONB NOT NULL DEFAULT '{}'::JSONB,
    chart_data JSONB,
    user_decision JSONB,
    ai_explanation TEXT,
    assumptions JSONB NOT NULL DEFAULT '{}'::JSONB,
    warnings TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    engine_version TEXT NOT NULL DEFAULT '1.0.0',
    status TEXT NOT NULL DEFAULT 'completed' CHECK (status IN ('pending', 'completed', 'failed', 'archived')),
    is_hypothetical BOOLEAN NOT NULL DEFAULT TRUE CHECK (is_hypothetical = TRUE),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_simulations_id_user UNIQUE (id, user_id)
);
ALTER TABLE public.simulations ENABLE ROW LEVEL SECURITY;


-- Source section: 007_life_simulator.sql <<<<<

-- Migration 007: Table 8 (life_simulation_sessions) and Table 9 (life_simulation_decisions)

CREATE TABLE IF NOT EXISTS public.life_simulation_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    current_month INTEGER NOT NULL DEFAULT 1 CHECK (current_month >= 1 AND current_month <= 12),
    virtual_income NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (virtual_income >= 0),
    virtual_expenses NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (virtual_expenses >= 0),
    virtual_cash NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (virtual_cash >= 0),
    virtual_emergency_fund NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (virtual_emergency_fund >= 0),
    virtual_investments NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (virtual_investments >= 0),
    virtual_debt NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (virtual_debt >= 0),
    current_scenario JSONB,
    initial_state JSONB NOT NULL DEFAULT '{}'::JSONB,
    final_report JSONB,
    state_version INTEGER NOT NULL DEFAULT 1 CHECK (state_version >= 1),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'abandoned')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    CONSTRAINT uq_life_sessions_id_user UNIQUE (id, user_id)
);
ALTER TABLE public.life_simulation_sessions ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.life_simulation_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES public.life_simulation_sessions(id) ON DELETE CASCADE,
    month_number INTEGER NOT NULL CHECK (month_number >= 1 AND month_number <= 12),
    scenario_title TEXT NOT NULL,
    scenario_description TEXT NOT NULL,
    available_options JSONB NOT NULL DEFAULT '[]'::JSONB,
    selected_option TEXT NOT NULL,
    state_before JSONB NOT NULL DEFAULT '{}'::JSONB,
    state_after JSONB NOT NULL DEFAULT '{}'::JSONB,
    financial_impact JSONB NOT NULL DEFAULT '{}'::JSONB,
    ai_feedback TEXT,
    learning_outcome TEXT,
    idempotency_key TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_life_decisions_session_month UNIQUE (session_id, month_number),
    CONSTRAINT uq_life_decisions_session_idem UNIQUE (session_id, idempotency_key)
);
ALTER TABLE public.life_simulation_decisions ENABLE ROW LEVEL SECURITY;


-- Source section: 008_scam_awareness.sql <<<<<

-- Migration 008: Table 10 (scam_scenarios) and Table 11 (scam_attempts)
-- Answer keys (correct_option, explanation) are NEVER exposed directly to frontend clients.

CREATE TABLE IF NOT EXISTS public.scam_scenarios (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scam_type TEXT NOT NULL,
    title TEXT NOT NULL,
    scenario_description TEXT NOT NULL,
    warning_signs TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    options JSONB NOT NULL DEFAULT '[]'::JSONB,
    correct_option TEXT NOT NULL,
    explanation TEXT NOT NULL,
    difficulty TEXT NOT NULL DEFAULT 'beginner' CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    is_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.scam_scenarios ENABLE ROW LEVEL SECURITY;

-- Public-facing view omitting answer key columns.
CREATE VIEW public.scam_scenarios_public AS
SELECT
    id,
    scam_type,
    title,
    scenario_description,
    warning_signs,
    options,
    difficulty,
    is_reviewed,
    created_at
FROM public.scam_scenarios;

CREATE TABLE IF NOT EXISTS public.scam_attempts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    scenario_id UUID NOT NULL REFERENCES public.scam_scenarios(id) ON DELETE RESTRICT,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    selected_option TEXT NOT NULL,
    is_correct BOOLEAN NOT NULL,
    ai_feedback TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.scam_attempts ENABLE ROW LEVEL SECURITY;


-- Source section: 009_financial_goals.sql <<<<<

-- Migration 009: Table 12 (financial_goals)
-- Hypothetical projections for each goal are stored in public.simulations.

CREATE TABLE IF NOT EXISTS public.financial_goals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    goal_name TEXT NOT NULL,
    goal_type TEXT NOT NULL CHECK (
        goal_type IN (
            'vehicle', 'education', 'house', 'emergency_savings',
            'marriage', 'retirement', 'business', 'custom'
        )
    ),
    target_amount NUMERIC(14,2) NOT NULL CHECK (target_amount > 0),
    current_savings NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (current_savings >= 0),
    monthly_contribution NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (monthly_contribution >= 0),
    target_date DATE NOT NULL,
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'paused', 'archived')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.financial_goals ENABLE ROW LEVEL SECURITY;


-- Source section: 010_financial_insights.sql <<<<<

-- Migration 010: Table 13 (financial_insights)

CREATE TABLE IF NOT EXISTS public.financial_insights (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    insight_type TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'info' CHECK (severity IN ('info', 'positive', 'warning', 'critical')),
    supporting_metrics JSONB NOT NULL DEFAULT '{}'::JSONB,
    educational_action TEXT,
    period_start DATE,
    period_end DATE,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (period_end IS NULL OR period_start IS NULL OR period_end >= period_start)
);
ALTER TABLE public.financial_insights ENABLE ROW LEVEL SECURITY;


-- Source section: 011_assessments.sql <<<<<

-- Migration 011: Tables 14 (assessment_questions), 15 (assessment_sessions), 16 (assessment_answers)
-- Correct answers remain backend-only via strict RLS + public view.

CREATE TABLE IF NOT EXISTS public.assessment_questions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lesson_id UUID REFERENCES public.financial_lessons(id) ON DELETE SET NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    question_type TEXT NOT NULL CHECK (
        question_type IN ('mcq', 'scenario', 'true_false', 'calculation', 'decision')
    ),
    question TEXT NOT NULL,
    options JSONB,
    correct_answer JSONB NOT NULL,
    explanation TEXT NOT NULL,
    is_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.assessment_questions ENABLE ROW LEVEL SECURITY;

-- Public-facing view omitting correct_answer and explanation.
CREATE VIEW public.assessment_questions_public AS
SELECT
    id,
    lesson_id,
    topic,
    difficulty,
    question_type,
    question,
    options,
    is_reviewed,
    created_at
FROM public.assessment_questions;

CREATE TABLE IF NOT EXISTS public.assessment_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    assessment_type TEXT NOT NULL DEFAULT 'adaptive_literacy',
    difficulty TEXT CHECK (difficulty IS NULL OR difficulty IN ('beginner', 'intermediate', 'advanced')),
    total_questions INTEGER NOT NULL DEFAULT 0 CHECK (total_questions >= 0),
    correct_answers INTEGER NOT NULL DEFAULT 0 CHECK (correct_answers >= 0),
    score NUMERIC(5,2) NOT NULL DEFAULT 0.00 CHECK (score >= 0 AND score <= 100),
    topic_wise_scores JSONB NOT NULL DEFAULT '{}'::JSONB,
    knowledge_gaps TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    ai_feedback TEXT,
    status TEXT NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress', 'completed', 'abandoned')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    CHECK (correct_answers <= total_questions)
);
ALTER TABLE public.assessment_sessions ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.assessment_answers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES public.assessment_sessions(id) ON DELETE CASCADE,
    question_id UUID NOT NULL REFERENCES public.assessment_questions(id) ON DELETE RESTRICT,
    presented_question JSONB NOT NULL DEFAULT '{}'::JSONB,
    user_answer JSONB NOT NULL,
    is_correct BOOLEAN NOT NULL,
    ai_feedback TEXT,
    answered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_assessment_answers_session_question UNIQUE (session_id, question_id)
);
ALTER TABLE public.assessment_answers ENABLE ROW LEVEL SECURITY;


-- Source section: 012_transactions.sql <<<<<

-- Migration 012: Table 20 (transactions)
-- Notification-reported transactions can NEVER be marked as bank-verified.

CREATE TABLE IF NOT EXISTS public.transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    external_event_id TEXT,
    amount NUMERIC(14,2) NOT NULL CHECK (amount > 0),
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('credit', 'debit')),
    category TEXT NOT NULL,
    merchant_name TEXT,
    payment_method TEXT NOT NULL DEFAULT 'upi',
    transaction_status TEXT NOT NULL DEFAULT 'completed'
        CHECK (transaction_status IN ('pending', 'completed', 'failed', 'reversed')),
    source TEXT NOT NULL DEFAULT 'synthetic'
        CHECK (source IN ('paytm_notification', 'manual_entry', 'statement_upload', 'synthetic')),
    virtual_roundup_amount NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (virtual_roundup_amount >= 0),
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    is_synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    transaction_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_transactions_id_user UNIQUE (id, user_id),
    CONSTRAINT chk_notification_never_verified
        CHECK (NOT (source = 'paytm_notification' AND is_verified = TRUE))
);
ALTER TABLE public.transactions ENABLE ROW LEVEL SECURITY;

CREATE UNIQUE INDEX IF NOT EXISTS uq_transactions_user_source_ext_id
    ON public.transactions (user_id, source, external_event_id)
    WHERE external_event_id IS NOT NULL;


-- Source section: 013_agent_tool_calls.sql <<<<<

-- Migration 013: Table 19 (agent_tool_calls)
-- Sanitised tool execution audit trail; never stores secrets, tokens, or hidden reasoning.

CREATE TABLE IF NOT EXISTS public.agent_tool_calls (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    message_id UUID REFERENCES public.chat_messages(id) ON DELETE SET NULL,
    tool_call_identifier TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    feature_type TEXT,
    input_parameters JSONB NOT NULL DEFAULT '{}'::JSONB,
    output_result JSONB NOT NULL DEFAULT '{}'::JSONB,
    simulation_id UUID REFERENCES public.simulations(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'completed' CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    execution_time_ms INTEGER CHECK (execution_time_ms IS NULL OR execution_time_ms >= 0),
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);
ALTER TABLE public.agent_tool_calls ENABLE ROW LEVEL SECURITY;


-- Source section: 014_dashboard_tables.sql <<<<<

-- Migration 014: Tables 21–27 supporting the five standalone dashboards.
-- All virtual investment records strictly enforce is_virtual = TRUE.

-- Table 21: financial_readiness_history
CREATE TABLE IF NOT EXISTS public.financial_readiness_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    readiness_score NUMERIC(5,2) NOT NULL CHECK (readiness_score >= 0 AND readiness_score <= 100),
    emergency_coverage_months NUMERIC(8,2) NOT NULL DEFAULT 0.00 CHECK (emergency_coverage_months >= 0),
    savings_ratio NUMERIC(8,4) NOT NULL DEFAULT 0.0000,
    debt_to_income_ratio NUMERIC(8,4) NOT NULL DEFAULT 0.0000 CHECK (debt_to_income_ratio >= 0),
    income_stability_score NUMERIC(5,2) NOT NULL DEFAULT 0.00 CHECK (income_stability_score >= 0 AND income_stability_score <= 100),
    monthly_surplus NUMERIC(14,2) NOT NULL DEFAULT 0.00,
    score_breakdown JSONB NOT NULL DEFAULT '{}'::JSONB,
    financial_profile_snapshot JSONB NOT NULL DEFAULT '{}'::JSONB,
    engine_version TEXT NOT NULL DEFAULT '1.0.0',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
ALTER TABLE public.financial_readiness_history ENABLE ROW LEVEL SECURITY;

-- Table 22: virtual_wallets
CREATE TABLE IF NOT EXISTS public.virtual_wallets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    virtual_cash_balance NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (virtual_cash_balance >= 0),
    total_virtual_contributions NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (total_virtual_contributions >= 0),
    currency TEXT NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    is_virtual BOOLEAN NOT NULL DEFAULT TRUE CHECK (is_virtual = TRUE),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_virtual_wallets_id_user UNIQUE (id, user_id)
);
ALTER TABLE public.virtual_wallets ENABLE ROW LEVEL SECURITY;

-- Table 23: virtual_investments
CREATE TABLE IF NOT EXISTS public.virtual_investments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    wallet_id UUID NOT NULL,
    asset_type TEXT NOT NULL CHECK (asset_type IN ('index_basket', 'debt_basket', 'gold_synthetic', 'fd_synthetic', 'liquid_cash')),
    asset_name TEXT NOT NULL,
    invested_amount NUMERIC(14,2) NOT NULL CHECK (invested_amount >= 0),
    virtual_units NUMERIC(20,8) NOT NULL CHECK (virtual_units >= 0),
    purchase_price NUMERIC(18,6) NOT NULL CHECK (purchase_price > 0),
    current_price NUMERIC(18,6) NOT NULL CHECK (current_price >= 0),
    current_value NUMERIC(14,2) NOT NULL CHECK (current_value >= 0),
    price_as_of TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    price_source TEXT NOT NULL DEFAULT 'synthetic_demo',
    is_virtual BOOLEAN NOT NULL DEFAULT TRUE CHECK (is_virtual = TRUE),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_virtual_investments_id_user UNIQUE (id, user_id),
    CONSTRAINT fk_vi_wallet_owner FOREIGN KEY (wallet_id, user_id)
        REFERENCES public.virtual_wallets(id, user_id) ON DELETE CASCADE
);
ALTER TABLE public.virtual_investments ENABLE ROW LEVEL SECURITY;

-- Table 24: virtual_wallet_ledger (append-only)
CREATE TABLE IF NOT EXISTS public.virtual_wallet_ledger (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    wallet_id UUID NOT NULL,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    transaction_id UUID,
    investment_id UUID,
    entry_type TEXT NOT NULL CHECK (
        entry_type IN (
            'roundup_credit',
            'virtual_deposit',
            'virtual_investment',
            'virtual_redemption',
            'virtual_adjustment'
        )
    ),
    amount NUMERIC(14,2) NOT NULL,
    balance_after NUMERIC(14,2) NOT NULL CHECK (balance_after >= 0),
    idempotency_key TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_vwl_wallet_owner FOREIGN KEY (wallet_id, user_id)
        REFERENCES public.virtual_wallets(id, user_id) ON DELETE CASCADE,
    CONSTRAINT fk_vwl_transaction_owner FOREIGN KEY (transaction_id, user_id)
        REFERENCES public.transactions(id, user_id) ON DELETE SET NULL (transaction_id),
    CONSTRAINT fk_vwl_investment_owner FOREIGN KEY (investment_id, user_id)
        REFERENCES public.virtual_investments(id, user_id) ON DELETE SET NULL (investment_id),
    CONSTRAINT uq_vwl_wallet_idempotency UNIQUE (wallet_id, idempotency_key)
);
ALTER TABLE public.virtual_wallet_ledger ENABLE ROW LEVEL SECURITY;

CREATE UNIQUE INDEX IF NOT EXISTS uq_vwl_no_duplicate_roundup
    ON public.virtual_wallet_ledger (wallet_id, transaction_id)
    WHERE entry_type = 'roundup_credit' AND transaction_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_vwl_transaction_owner
    ON public.virtual_wallet_ledger (transaction_id, user_id)
    WHERE transaction_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_vwl_investment_owner
    ON public.virtual_wallet_ledger (investment_id, user_id)
    WHERE investment_id IS NOT NULL;

-- Table 25: adaptive_sip_plans
CREATE TABLE IF NOT EXISTS public.adaptive_sip_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    plan_name TEXT NOT NULL,
    target_monthly_amount NUMERIC(14,2) NOT NULL CHECK (target_monthly_amount >= 0),
    minimum_amount NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (minimum_amount >= 0),
    maximum_amount NUMERIC(14,2) NOT NULL CHECK (maximum_amount >= minimum_amount),
    emergency_reserve_months NUMERIC(5,2) NOT NULL DEFAULT 3.00 CHECK (emergency_reserve_months >= 0),
    affordability_rules JSONB NOT NULL DEFAULT '{}'::JSONB,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'archived')),
    is_virtual BOOLEAN NOT NULL DEFAULT TRUE CHECK (is_virtual = TRUE),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_adaptive_sip_target_bounds CHECK (
        target_monthly_amount >= minimum_amount AND target_monthly_amount <= maximum_amount
    ),
    CONSTRAINT uq_adaptive_sip_plans_id_user UNIQUE (id, user_id)
);
ALTER TABLE public.adaptive_sip_plans ENABLE ROW LEVEL SECURITY;

-- Table 26: adaptive_sip_history
CREATE TABLE IF NOT EXISTS public.adaptive_sip_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    plan_id UUID NOT NULL,
    contribution_month DATE NOT NULL,
    monthly_income NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (monthly_income >= 0),
    monthly_expenses NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (monthly_expenses >= 0),
    available_surplus NUMERIC(14,2) NOT NULL DEFAULT 0.00,
    fixed_sip_amount NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (fixed_sip_amount >= 0),
    adaptive_sip_amount NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (adaptive_sip_amount >= 0),
    actual_virtual_contribution NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (actual_virtual_contribution >= 0),
    pause_reason TEXT,
    calculation_details JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_ash_plan_owner FOREIGN KEY (plan_id, user_id)
        REFERENCES public.adaptive_sip_plans(id, user_id) ON DELETE CASCADE,
    CONSTRAINT uq_adaptive_sip_history_plan_month UNIQUE (plan_id, contribution_month)
);
ALTER TABLE public.adaptive_sip_history ENABLE ROW LEVEL SECURITY;

-- Table 27: financial_analytics_snapshots
CREATE TABLE IF NOT EXISTS public.financial_analytics_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    period_start DATE NOT NULL,
    period_end DATE NOT NULL,
    total_income NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (total_income >= 0),
    total_expenses NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (total_expenses >= 0),
    total_savings NUMERIC(14,2) NOT NULL DEFAULT 0.00,
    total_virtual_roundups NUMERIC(14,2) NOT NULL DEFAULT 0.00 CHECK (total_virtual_roundups >= 0),
    spending_categories JSONB NOT NULL DEFAULT '[]'::JSONB,
    spending_anomalies JSONB NOT NULL DEFAULT '[]'::JSONB,
    cashflow_forecast JSONB NOT NULL DEFAULT '{}'::JSONB,
    portfolio_summary JSONB NOT NULL DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (period_end >= period_start),
    CONSTRAINT uq_analytics_snapshots_user_period UNIQUE (user_id, period_start, period_end)
);
ALTER TABLE public.financial_analytics_snapshots ENABLE ROW LEVEL SECURITY;


-- RLS is enabled immediately after each table is created; policies follow below.

-- Source section: 015_indexes.sql <<<<<

-- Migration 015: Performance and RLS ownership indexes (no duplicate indexes).

CREATE INDEX IF NOT EXISTS idx_conversations_user_updated
    ON public.conversations (user_id, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_chat_messages_conv_seq
    ON public.chat_messages (conversation_id, sequence_number);

CREATE INDEX IF NOT EXISTS idx_simulations_user_created
    ON public.simulations (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_simulations_user_type
    ON public.simulations (user_id, simulation_type);

CREATE INDEX IF NOT EXISTS idx_transactions_user_tx_at
    ON public.transactions (user_id, transaction_at DESC);

CREATE INDEX IF NOT EXISTS idx_investment_fears_user_created
    ON public.investment_fears (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_financial_insights_user_created
    ON public.financial_insights (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_learning_progress_user_lesson
    ON public.learning_progress (user_id, lesson_id);

CREATE INDEX IF NOT EXISTS idx_financial_goals_user_status
    ON public.financial_goals (user_id, status);

CREATE INDEX IF NOT EXISTS idx_assessment_sessions_user_started
    ON public.assessment_sessions (user_id, started_at DESC);

CREATE INDEX IF NOT EXISTS idx_agent_tool_calls_conv_started
    ON public.agent_tool_calls (conversation_id, started_at);

CREATE INDEX IF NOT EXISTS idx_virtual_wallet_ledger_wallet_created
    ON public.virtual_wallet_ledger (wallet_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_financial_readiness_user_created
    ON public.financial_readiness_history (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_adaptive_sip_history_user_month
    ON public.adaptive_sip_history (user_id, contribution_month);

-- Additional FK / ownership lookup indexes
CREATE INDEX IF NOT EXISTS idx_life_sessions_user_status
    ON public.life_simulation_sessions (user_id, status);

CREATE INDEX IF NOT EXISTS idx_scam_attempts_user_created
    ON public.scam_attempts (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_virtual_investments_user_wallet
    ON public.virtual_investments (user_id, wallet_id);


-- Source section: 016_functions_triggers.sql <<<<<

-- Migration 016: Database functions and triggers
-- Uses SECURITY INVOKER wherever possible; SECURITY DEFINER functions use an
-- empty search_path, schema-qualified object references, and explicit checks.

-- 1. Automatic updated_at maintenance
CREATE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'profiles', 'financial_profiles', 'conversations', 'chat_messages',
        'financial_lessons', 'learning_paths', 'learning_progress',
        'simulations', 'financial_goals', 'virtual_wallets',
        'virtual_investments', 'adaptive_sip_plans'
    ] LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON public.%I
             FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();',
            tbl, tbl
        );
    END LOOP;
END;
$$;

-- 2. Auto-create profile row after Supabase Auth signup
CREATE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.profiles (id, full_name, preferred_language, is_demo_user)
    VALUES (
        NEW.id,
        COALESCE(NEW.raw_user_meta_data->>'full_name', ''),
        CASE
            WHEN NEW.raw_user_meta_data->>'preferred_language' IN ('en', 'hi', 'mr', 'hinglish')
            THEN NEW.raw_user_meta_data->>'preferred_language'
            ELSE 'en'
        END,
        FALSE
    )
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.virtual_wallets (user_id, virtual_cash_balance, total_virtual_contributions)
    VALUES (NEW.id, 0.00, 0.00)
    ON CONFLICT (user_id) DO NOTHING;

    RETURN NEW;
END;
$$;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- 3. Prevent authenticated clients from mutating server-controlled profile attributes
CREATE FUNCTION public.protect_profile_server_fields()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    IF current_setting('role', TRUE) IN ('authenticated', 'anon') THEN
        IF NEW.id <> OLD.id OR NEW.is_demo_user <> OLD.is_demo_user THEN
            RAISE EXCEPTION 'Cannot modify server-controlled profile fields.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_profiles_protect_fields
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.protect_profile_server_fields();

-- 4. Validate all ordered_lesson_ids in learning_paths exist in financial_lessons
CREATE FUNCTION public.validate_learning_path_lessons()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    missing_count INTEGER;
BEGIN
    IF array_length(NEW.ordered_lesson_ids, 1) IS NULL THEN
        RETURN NEW;
    END IF;
    SELECT COUNT(*) INTO missing_count
    FROM unnest(NEW.ordered_lesson_ids) AS lid
    LEFT JOIN public.financial_lessons fl ON fl.id = lid
    WHERE fl.id IS NULL;

    IF missing_count > 0 THEN
        RAISE EXCEPTION 'learning_paths contains % non-existent lesson ID(s).', missing_count;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_learning_paths_validate_lessons
    BEFORE INSERT OR UPDATE OF ordered_lesson_ids ON public.learning_paths
    FOR EACH ROW EXECUTE FUNCTION public.validate_learning_path_lessons();

-- 5. Enforce cross-table conversation ownership on child records
CREATE FUNCTION public.enforce_cross_table_ownership()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    conv_owner UUID;
BEGIN
    IF NEW.conversation_id IS NOT NULL THEN
        SELECT user_id INTO conv_owner FROM public.conversations WHERE id = NEW.conversation_id;
        IF conv_owner IS NULL OR conv_owner <> NEW.user_id THEN
            RAISE EXCEPTION 'Cross-table ownership violation: conversation does not belong to user.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'investment_fears', 'simulations', 'life_simulation_sessions',
        'scam_attempts', 'financial_insights', 'assessment_sessions'
    ] LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%I_conv_owner BEFORE INSERT OR UPDATE OF conversation_id, user_id
             ON public.%I FOR EACH ROW EXECUTE FUNCTION public.enforce_cross_table_ownership();',
            tbl, tbl
        );
    END LOOP;
END;
$$;

-- 6. Bump conversations.updated_at when a chat message is inserted
CREATE FUNCTION public.bump_conversation_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    UPDATE public.conversations SET updated_at = NOW() WHERE id = NEW.conversation_id;
    RETURN NEW;
END;
$$;
CREATE TRIGGER trg_chat_messages_bump_conv
    AFTER INSERT ON public.chat_messages
    FOR EACH ROW EXECUTE FUNCTION public.bump_conversation_updated_at();

-- 7. Enforce append-only virtual_wallet_ledger (block UPDATE and DELETE)
CREATE FUNCTION public.prevent_ledger_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    RAISE EXCEPTION 'virtual_wallet_ledger is append-only; UPDATE and DELETE are forbidden.';
END;
$$;
CREATE TRIGGER trg_vwl_immutable
    BEFORE UPDATE OR DELETE ON public.virtual_wallet_ledger
    FOR EACH ROW EXECUTE FUNCTION public.prevent_ledger_mutation();

-- 8. Atomic chat message append with concurrency-safe sequence allocation & idempotency
CREATE FUNCTION public.append_chat_message_atomic(
    p_conversation_id UUID,
    p_role TEXT,
    p_content TEXT,
    p_message_type TEXT DEFAULT 'text',
    p_language TEXT DEFAULT 'en',
    p_client_message_id UUID DEFAULT NULL,
    p_original_text TEXT DEFAULT NULL,
    p_translated_text TEXT DEFAULT NULL,
    p_audio_storage_path TEXT DEFAULT NULL,
    p_components JSONB DEFAULT '[]'::JSONB,
    p_suggested_questions JSONB DEFAULT '[]'::JSONB,
    p_warnings JSONB DEFAULT '[]'::JSONB,
    p_feature_type TEXT DEFAULT NULL,
    p_model_name TEXT DEFAULT NULL,
    p_metadata JSONB DEFAULT '{}'::JSONB,
    p_status TEXT DEFAULT 'completed'
)
RETURNS public.chat_messages
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_existing public.chat_messages;
    v_next_seq BIGINT;
    v_inserted public.chat_messages;
BEGIN
    -- Lock the conversation row to serialize sequence numbering per conversation
    PERFORM 1 FROM public.conversations WHERE id = p_conversation_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Conversation % not found.', p_conversation_id;
    END IF;

    IF p_client_message_id IS NOT NULL THEN
        SELECT * INTO v_existing
        FROM public.chat_messages
        WHERE conversation_id = p_conversation_id
          AND client_message_id = p_client_message_id;
        IF FOUND THEN
            RETURN v_existing;
        END IF;
    END IF;

    SELECT COALESCE(MAX(sequence_number), 0) + 1 INTO v_next_seq
    FROM public.chat_messages
    WHERE conversation_id = p_conversation_id;

    INSERT INTO public.chat_messages (
        conversation_id, sequence_number, client_message_id, role, content,
        message_type, language, original_text, translated_text, audio_storage_path,
        components, suggested_questions, warnings, feature_type, model_name,
        metadata, status
    ) VALUES (
        p_conversation_id, v_next_seq, p_client_message_id, p_role, p_content,
        p_message_type, p_language, p_original_text, p_translated_text, p_audio_storage_path,
        p_components, p_suggested_questions, p_warnings, p_feature_type, p_model_name,
        p_metadata, p_status
    )
    RETURNING * INTO v_inserted;

    RETURN v_inserted;
END;
$$;

-- 9. Atomic virtual wallet balance update + append-only ledger insert
CREATE FUNCTION public.record_virtual_wallet_entry(
    p_wallet_id UUID,
    p_user_id UUID,
    p_entry_type TEXT,
    p_amount NUMERIC(14,2),
    p_idempotency_key TEXT,
    p_transaction_id UUID DEFAULT NULL,
    p_investment_id UUID DEFAULT NULL,
    p_metadata JSONB DEFAULT '{}'::JSONB
)
RETURNS public.virtual_wallet_ledger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_wallet public.virtual_wallets;
    v_existing public.virtual_wallet_ledger;
    v_new_balance NUMERIC(14,2);
    v_new_contrib NUMERIC(14,2);
    v_entry public.virtual_wallet_ledger;
BEGIN
    SELECT * INTO v_wallet
    FROM public.virtual_wallets
    WHERE id = p_wallet_id AND user_id = p_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Virtual wallet not found or unauthorized.';
    END IF;

    SELECT * INTO v_existing
    FROM public.virtual_wallet_ledger
    WHERE wallet_id = p_wallet_id AND idempotency_key = p_idempotency_key;
    IF FOUND THEN
        RETURN v_existing;
    END IF;

    v_new_balance := v_wallet.virtual_cash_balance + p_amount;
    IF v_new_balance < 0 THEN
        RAISE EXCEPTION 'Insufficient virtual wallet balance (available: %, delta: %).',
            v_wallet.virtual_cash_balance, p_amount;
    END IF;

    v_new_contrib := v_wallet.total_virtual_contributions +
        CASE WHEN p_entry_type IN ('roundup_credit', 'virtual_deposit') AND p_amount > 0 THEN p_amount ELSE 0 END;

    UPDATE public.virtual_wallets
    SET virtual_cash_balance = v_new_balance,
        total_virtual_contributions = v_new_contrib
    WHERE id = p_wallet_id;

    INSERT INTO public.virtual_wallet_ledger (
        wallet_id, user_id, transaction_id, investment_id,
        entry_type, amount, balance_after, idempotency_key, metadata
    ) VALUES (
        p_wallet_id, p_user_id, p_transaction_id, p_investment_id,
        p_entry_type, p_amount, v_new_balance, p_idempotency_key, p_metadata
    )
    RETURNING * INTO v_entry;

    RETURN v_entry;
END;
$$;

-- 10. Atomic life simulation decision processing with optimistic version check
CREATE FUNCTION public.apply_life_simulation_decision_atomic(
    p_session_id UUID,
    p_user_id UUID,
    p_expected_version INTEGER,
    p_month_number INTEGER,
    p_scenario_title TEXT,
    p_scenario_description TEXT,
    p_available_options JSONB,
    p_selected_option TEXT,
    p_state_after JSONB,
    p_financial_impact JSONB,
    p_ai_feedback TEXT,
    p_learning_outcome TEXT,
    p_idempotency_key TEXT,
    p_next_scenario JSONB DEFAULT NULL
)
RETURNS public.life_simulation_decisions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_session public.life_simulation_sessions;
    v_existing public.life_simulation_decisions;
    v_before JSONB;
    v_decision public.life_simulation_decisions;
    v_next_month INTEGER;
    v_status TEXT;
BEGIN
    SELECT * INTO v_session
    FROM public.life_simulation_sessions
    WHERE id = p_session_id AND user_id = p_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Life simulation session not found or unauthorized.';
    END IF;

    SELECT * INTO v_existing
    FROM public.life_simulation_decisions
    WHERE session_id = p_session_id AND idempotency_key = p_idempotency_key;
    IF FOUND THEN
        RETURN v_existing;
    END IF;

    IF v_session.status <> 'active' THEN
        RAISE EXCEPTION 'Life simulation session is not active.';
    END IF;

    IF v_session.state_version <> p_expected_version THEN
        RAISE EXCEPTION 'Concurrent state modification detected (expected version %, actual %).',
            p_expected_version, v_session.state_version;
    END IF;

    v_before := jsonb_build_object(
        'virtual_income', v_session.virtual_income,
        'virtual_expenses', v_session.virtual_expenses,
        'virtual_cash', v_session.virtual_cash,
        'virtual_emergency_fund', v_session.virtual_emergency_fund,
        'virtual_investments', v_session.virtual_investments,
        'virtual_debt', v_session.virtual_debt,
        'current_month', v_session.current_month
    );

    v_next_month := LEAST(12, p_month_number + 1);
    v_status := CASE WHEN p_month_number >= 12 THEN 'completed' ELSE 'active' END;

    INSERT INTO public.life_simulation_decisions (
        session_id, month_number, scenario_title, scenario_description,
        available_options, selected_option, state_before, state_after,
        financial_impact, ai_feedback, learning_outcome, idempotency_key
    ) VALUES (
        p_session_id, p_month_number, p_scenario_title, p_scenario_description,
        p_available_options, p_selected_option, v_before, p_state_after,
        p_financial_impact, p_ai_feedback, p_learning_outcome, p_idempotency_key
    )
    RETURNING * INTO v_decision;

    UPDATE public.life_simulation_sessions
    SET current_month = v_next_month,
        virtual_income = COALESCE((p_state_after->>'virtual_income')::NUMERIC(14,2), virtual_income),
        virtual_expenses = COALESCE((p_state_after->>'virtual_expenses')::NUMERIC(14,2), virtual_expenses),
        virtual_cash = COALESCE((p_state_after->>'virtual_cash')::NUMERIC(14,2), virtual_cash),
        virtual_emergency_fund = COALESCE((p_state_after->>'virtual_emergency_fund')::NUMERIC(14,2), virtual_emergency_fund),
        virtual_investments = COALESCE((p_state_after->>'virtual_investments')::NUMERIC(14,2), virtual_investments),
        virtual_debt = COALESCE((p_state_after->>'virtual_debt')::NUMERIC(14,2), virtual_debt),
        current_scenario = p_next_scenario,
        state_version = state_version + 1,
        status = v_status,
        completed_at = CASE WHEN v_status = 'completed' THEN NOW() ELSE NULL END
    WHERE id = p_session_id;

    RETURN v_decision;
END;
$$;

-- 11. Safe assessment score recalculation (backend-only)
CREATE FUNCTION public.recalculate_assessment_session_score(p_session_id UUID)
RETURNS public.assessment_sessions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_total INTEGER;
    v_correct INTEGER;
    v_score NUMERIC(5,2);
    v_updated public.assessment_sessions;
BEGIN
    SELECT COUNT(*), COUNT(*) FILTER (WHERE is_correct)
    INTO v_total, v_correct
    FROM public.assessment_answers
    WHERE session_id = p_session_id;

    v_score := CASE WHEN v_total > 0 THEN ROUND((v_correct::NUMERIC / v_total::NUMERIC) * 100.0, 2) ELSE 0.00 END;

    UPDATE public.assessment_sessions
    SET total_questions = GREATEST(total_questions, v_total),
        correct_answers = v_correct,
        score = v_score
    WHERE id = p_session_id
    RETURNING * INTO v_updated;

    RETURN v_updated;
END;
$$;

-- 12. User-owned data deletion workflow (preserves auth.users row until Auth deletion)
-- This function only defines the explicit deletion endpoint; it performs no work at migration time.
CREATE FUNCTION public.delete_user_owned_data(p_user_id UUID)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF current_setting('role', TRUE) IS DISTINCT FROM 'service_role'
       AND auth.uid() IS DISTINCT FROM p_user_id THEN
        RAISE EXCEPTION 'Unauthorized data deletion attempt.';
    END IF;

    DELETE FROM public.conversations WHERE user_id = p_user_id;
    DELETE FROM public.investment_fears WHERE user_id = p_user_id;
    DELETE FROM public.learning_paths WHERE user_id = p_user_id;
    DELETE FROM public.simulations WHERE user_id = p_user_id;
    DELETE FROM public.life_simulation_sessions WHERE user_id = p_user_id;
    DELETE FROM public.scam_attempts WHERE user_id = p_user_id;
    DELETE FROM public.financial_goals WHERE user_id = p_user_id;
    DELETE FROM public.financial_insights WHERE user_id = p_user_id;
    DELETE FROM public.assessment_sessions WHERE user_id = p_user_id;
    DELETE FROM public.transactions WHERE user_id = p_user_id;
    DELETE FROM public.financial_readiness_history WHERE user_id = p_user_id;
    DELETE FROM public.adaptive_sip_plans WHERE user_id = p_user_id;
    DELETE FROM public.financial_analytics_snapshots WHERE user_id = p_user_id;
    DELETE FROM public.financial_profiles WHERE user_id = p_user_id;
    DELETE FROM storage.objects
    WHERE bucket_id IN ('voice-recordings', 'generated-audio', 'financial-reports')
      AND (storage.foldername(name))[1] = p_user_id::TEXT;
    -- Deleting the profile cascades to remaining user-owned rows (wallet,
    -- virtual holdings/ledger, and SIP history) while leaving auth.users intact.
    DELETE FROM public.profiles WHERE id = p_user_id;
END;
$$;

-- Lock down SECURITY DEFINER RPC execution to service_role only (except user-scoped deletion)
REVOKE ALL ON FUNCTION public.append_chat_message_atomic FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.record_virtual_wallet_entry FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.apply_life_simulation_decision_atomic FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.recalculate_assessment_session_score FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.delete_user_owned_data FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.append_chat_message_atomic TO service_role;
GRANT EXECUTE ON FUNCTION public.record_virtual_wallet_entry TO service_role;
GRANT EXECUTE ON FUNCTION public.apply_life_simulation_decision_atomic TO service_role;
GRANT EXECUTE ON FUNCTION public.recalculate_assessment_session_score TO service_role;
GRANT EXECUTE ON FUNCTION public.delete_user_owned_data TO authenticated, service_role;


-- Source section: 017_rls_policies.sql <<<<<

-- Migration 017: Least-privilege grants, Row Level Security on all 27 tables, and Realtime publication.

-- Restrict default schema privileges
-- Reset default grants only on the 27 new application tables, then grant
-- the minimum direct-client rights below. No other public tables are touched.
REVOKE ALL ON TABLE
    public.profiles, public.financial_profiles, public.conversations, public.chat_messages,
    public.financial_lessons, public.investment_fears, public.learning_paths, public.learning_progress,
    public.simulations, public.life_simulation_sessions, public.life_simulation_decisions,
    public.scam_scenarios, public.scam_attempts, public.financial_goals, public.financial_insights,
    public.assessment_questions, public.assessment_sessions, public.assessment_answers,
    public.transactions, public.agent_tool_calls, public.financial_readiness_history,
    public.virtual_wallets, public.virtual_investments, public.virtual_wallet_ledger,
    public.adaptive_sip_plans, public.adaptive_sip_history, public.financial_analytics_snapshots
FROM anon, authenticated;
REVOKE ALL ON TABLE public.scam_scenarios_public, public.assessment_questions_public
FROM anon, authenticated;

-- Answer-key tables: NEVER directly accessible by anon or authenticated clients.
-- Expose only safe public views without correct answers/explanations.
GRANT SELECT ON public.scam_scenarios_public TO authenticated;
GRANT SELECT ON public.assessment_questions_public TO authenticated;

-- Reviewed educational lessons readable by authenticated users (RLS filters is_reviewed = TRUE)
GRANT SELECT ON public.financial_lessons TO authenticated;

-- User-editable tables (strictly scoped by RLS)
GRANT SELECT, UPDATE ON public.profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.financial_profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.conversations TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.financial_goals TO authenticated;
GRANT SELECT, INSERT, DELETE ON public.transactions TO authenticated;
GRANT SELECT ON public.financial_insights TO authenticated;
GRANT UPDATE (is_read) ON public.financial_insights TO authenticated;
GRANT SELECT, INSERT, UPDATE ON public.adaptive_sip_plans TO authenticated;

-- Server-computed / append-only tables: SELECT only for authenticated clients!
-- Backend service_role performs validated writes after explicit ownership checks.
GRANT SELECT ON public.chat_messages TO authenticated;
GRANT SELECT ON public.agent_tool_calls TO authenticated;
GRANT SELECT ON public.investment_fears TO authenticated;
GRANT SELECT ON public.learning_paths TO authenticated;
GRANT SELECT ON public.learning_progress TO authenticated;
GRANT SELECT ON public.simulations TO authenticated;
GRANT SELECT ON public.life_simulation_sessions TO authenticated;
GRANT SELECT ON public.life_simulation_decisions TO authenticated;
GRANT SELECT ON public.scam_attempts TO authenticated;
GRANT SELECT ON public.assessment_sessions TO authenticated;
GRANT SELECT ON public.assessment_answers TO authenticated;
GRANT SELECT ON public.financial_readiness_history TO authenticated;
GRANT SELECT ON public.virtual_wallets TO authenticated;
GRANT SELECT ON public.virtual_investments TO authenticated;
GRANT SELECT ON public.virtual_wallet_ledger TO authenticated;
GRANT SELECT ON public.adaptive_sip_history TO authenticated;
GRANT SELECT ON public.financial_analytics_snapshots TO authenticated;

-- The FastAPI backend uses the server-only service_role key and performs
-- authenticated-user ownership checks before repository operations. RLS stays
-- enabled for client roles; these grants only let the trusted backend access
-- the tables it uses.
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


-- 1. profiles
CREATE POLICY profiles_select_own ON public.profiles FOR SELECT USING (auth.uid() = id);
CREATE POLICY profiles_update_own ON public.profiles FOR UPDATE USING (auth.uid() = id) WITH CHECK (auth.uid() = id);

-- 2. financial_profiles
CREATE POLICY fp_all_own ON public.financial_profiles FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- 3. investment_fears (read-only for client)
CREATE POLICY fears_select_own ON public.investment_fears FOR SELECT USING (auth.uid() = user_id);

-- 4. financial_lessons (reviewed content only for clients)
CREATE POLICY lessons_select_reviewed ON public.financial_lessons FOR SELECT USING (is_reviewed = TRUE);

-- 5. learning_paths (read-only for client)
CREATE POLICY lp_select_own ON public.learning_paths FOR SELECT USING (auth.uid() = user_id);

-- 6. learning_progress (read-only for client)
CREATE POLICY lprog_select_own ON public.learning_progress FOR SELECT USING (auth.uid() = user_id);

-- 7. simulations (read-only for client; calculated server-side)
CREATE POLICY sim_select_own ON public.simulations FOR SELECT USING (auth.uid() = user_id);

-- 8. life_simulation_sessions (read-only for client)
CREATE POLICY life_sess_select_own ON public.life_simulation_sessions FOR SELECT USING (auth.uid() = user_id);

-- 9. life_simulation_decisions (ownership verified via parent session)
CREATE POLICY life_dec_select_own ON public.life_simulation_decisions FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.life_simulation_sessions s
        WHERE s.id = session_id AND s.user_id = auth.uid()
    ));

-- 10. scam_scenarios (no direct client policy -> denied by default)
-- 11. scam_attempts
CREATE POLICY scam_att_select_own ON public.scam_attempts FOR SELECT USING (auth.uid() = user_id);

-- 12. financial_goals
CREATE POLICY goals_all_own ON public.financial_goals FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- 13. financial_insights (client may only read and mark is_read)
CREATE POLICY insights_select_own ON public.financial_insights FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY insights_update_own ON public.financial_insights FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- 14. assessment_questions (no direct client policy -> denied by default)
-- 15. assessment_sessions
CREATE POLICY assess_sess_select_own ON public.assessment_sessions FOR SELECT USING (auth.uid() = user_id);

-- 16. assessment_answers (ownership verified via parent session)
CREATE POLICY assess_ans_select_own ON public.assessment_answers FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.assessment_sessions s
        WHERE s.id = session_id AND s.user_id = auth.uid()
    ));

-- 17. conversations
CREATE POLICY conv_all_own ON public.conversations FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- 18. chat_messages (SELECT only for clients; backend creates assistant/tool/validated user messages)
CREATE POLICY msg_select_own ON public.chat_messages FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.conversations c
        WHERE c.id = conversation_id AND c.user_id = auth.uid()
    ));

-- 19. agent_tool_calls (SELECT only via parent conversation ownership)
CREATE POLICY tool_calls_select_own ON public.agent_tool_calls FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.conversations c
        WHERE c.id = conversation_id AND c.user_id = auth.uid()
    ));

-- 20. transactions
CREATE POLICY tx_select_own ON public.transactions FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY tx_insert_own ON public.transactions FOR INSERT
    WITH CHECK (auth.uid() = user_id AND NOT (source = 'paytm_notification' AND is_verified = TRUE));
CREATE POLICY tx_delete_own ON public.transactions FOR DELETE USING (auth.uid() = user_id);

-- 21–27: Dashboard tables (read-only except adaptive_sip_plans configuration)
CREATE POLICY readiness_select_own ON public.financial_readiness_history FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY vwallet_select_own ON public.virtual_wallets FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY vinv_select_own ON public.virtual_investments FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY vwl_select_own ON public.virtual_wallet_ledger FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY sip_plan_all_own ON public.adaptive_sip_plans FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY sip_hist_select_own ON public.adaptive_sip_history FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY analytics_select_own ON public.financial_analytics_snapshots FOR SELECT USING (auth.uid() = user_id);

-- Enable Supabase Realtime ONLY for tables needing live UI sync
DO $$
DECLARE
    rt_tbl TEXT;
BEGIN
    IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        FOREACH rt_tbl IN ARRAY ARRAY[
            'chat_messages', 'conversations', 'transactions',
            'virtual_wallets', 'virtual_investments',
            'learning_progress', 'financial_insights'
        ] LOOP
            IF NOT EXISTS (
                SELECT 1 FROM pg_publication_tables
                WHERE pubname = 'supabase_realtime'
                  AND schemaname = 'public'
                  AND tablename = rt_tbl
            ) THEN
                EXECUTE format('ALTER PUBLICATION supabase_realtime ADD TABLE public.%I;', rt_tbl);
            END IF;
        END LOOP;
    END IF;
END;
$$;


-- Source section: 018_storage_policies.sql <<<<<

-- Migration 018: Private Supabase Storage buckets and user-scoped RLS policies
-- Object path convention: {user_id}/{conversation_id}/{file_id}

-- The table remains protected by Supabase-managed RLS. These SQL privileges
-- expose only the operations for which owner-folder policies are defined.
GRANT SELECT, INSERT, DELETE ON TABLE storage.objects TO authenticated;

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    (
        'voice-recordings',
        'voice-recordings',
        FALSE,
        10485760,
        ARRAY['audio/wav', 'audio/mpeg', 'audio/webm', 'audio/ogg', 'audio/mp4', 'audio/aac']
    ),
    (
        'generated-audio',
        'generated-audio',
        FALSE,
        10485760,
        ARRAY['audio/wav', 'audio/mpeg', 'audio/ogg']
    ),
    (
        'financial-reports',
        'financial-reports',
        FALSE,
        10485760,
        ARRAY['application/pdf', 'application/json', 'text/csv']
    )
ON CONFLICT (id) DO NOTHING;

-- Enforce private user-scoped folder access: first path segment MUST match auth.uid()
CREATE POLICY niveshsetu_storage_select_own
    ON storage.objects FOR SELECT TO authenticated
    USING (
        bucket_id IN ('voice-recordings', 'generated-audio', 'financial-reports')
        AND (storage.foldername(name))[1] = auth.uid()::TEXT
    );
CREATE POLICY niveshsetu_storage_insert_own
    ON storage.objects FOR INSERT TO authenticated
    WITH CHECK (
        bucket_id IN ('voice-recordings', 'generated-audio', 'financial-reports')
        AND (storage.foldername(name))[1] = auth.uid()::TEXT
    );
CREATE POLICY niveshsetu_storage_delete_own
    ON storage.objects FOR DELETE TO authenticated
    USING (
        bucket_id IN ('voice-recordings', 'generated-audio', 'financial-reports')
        AND (storage.foldername(name))[1] = auth.uid()::TEXT
    );


-- 019_virtual_purchase.sql
-- Serialize retries with the existing wallet lock. A failed debit rolls back the holding.
CREATE FUNCTION public.invest_virtual_atomic(
    p_user_id UUID, p_wallet_id UUID, p_key TEXT, p_amount NUMERIC,
    p_asset TEXT, p_name TEXT, p_price NUMERIC
) RETURNS public.virtual_wallet_ledger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    previous public.virtual_wallet_ledger;
    holding UUID;
BEGIN
    PERFORM 1 FROM public.virtual_wallets
        WHERE id = p_wallet_id AND user_id = p_user_id FOR UPDATE;
    IF NOT FOUND OR p_amount <= 0 OR p_price <= 0 OR round(p_amount,2) <> p_amount THEN
        RAISE EXCEPTION 'Invalid virtual purchase';
    END IF;
    SELECT * INTO previous FROM public.virtual_wallet_ledger
        WHERE wallet_id = p_wallet_id AND idempotency_key = p_key;
    IF FOUND THEN
        RETURN previous;
    END IF;
    INSERT INTO public.virtual_investments
        (user_id,wallet_id,asset_type,asset_name,invested_amount,virtual_units,purchase_price,current_price,current_value)
        VALUES (p_user_id,p_wallet_id,p_asset,p_name,p_amount,p_amount/p_price,p_price,p_price,p_amount)
        RETURNING id INTO holding;
    RETURN public.record_virtual_wallet_entry(p_wallet_id,p_user_id,'virtual_investment',
        -p_amount,p_key,NULL,holding,jsonb_build_object('asset_type',p_asset));
END;
$$;
REVOKE ALL ON FUNCTION public.invest_virtual_atomic FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.invest_virtual_atomic TO service_role;

-- 020_virtual_purchase.sql
-- One simulated expense and its round-up share the same wallet lock and transaction.
CREATE FUNCTION public.virtual_purchase_atomic(p_user_id uuid, p_wallet_id uuid, p_tx jsonb)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
    cash numeric;
    cost numeric := (p_tx->>'amount')::numeric;
    bonus numeric := (p_tx->>'virtual_roundup_amount')::numeric;
    event_id text := p_tx->>'external_event_id';
    origin text := p_tx->>'source';
    purchase uuid;
BEGIN
    SELECT virtual_cash_balance INTO STRICT cash FROM public.virtual_wallets
      WHERE id = p_wallet_id AND user_id = p_user_id FOR UPDATE;
    IF EXISTS (SELECT 1 FROM public.transactions WHERE user_id = p_user_id
               AND source = origin AND external_event_id = event_id) THEN
        RETURN 'duplicate';
    END IF;
    IF cash < cost THEN RETURN 'insufficient'; END IF;
    INSERT INTO public.transactions
        (user_id, external_event_id, amount, transaction_type, category, merchant_name,
         payment_method, source, virtual_roundup_amount, is_synthetic, transaction_at)
    VALUES (p_user_id, event_id, cost, 'debit', p_tx->>'category', p_tx->>'merchant_name',
            'virtual_wallet', origin, bonus, origin = 'synthetic',
            coalesce((p_tx->>'transaction_at')::timestamptz, now()))
    RETURNING id INTO purchase;
    PERFORM public.record_virtual_wallet_entry(p_wallet_id,p_user_id,'virtual_adjustment',
        -cost,'expense_' || purchase,purchase,NULL,jsonb_build_object('reason','expense'));
    IF bonus > 0 THEN
        PERFORM public.record_virtual_wallet_entry(p_wallet_id,p_user_id,'roundup_credit',
            bonus,'roundup_' || purchase,purchase,NULL,jsonb_build_object('source',origin));
    END IF;
    RETURN 'created';
END;
$$;
REVOKE ALL ON FUNCTION public.virtual_purchase_atomic FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.virtual_purchase_atomic TO service_role;

COMMIT;
