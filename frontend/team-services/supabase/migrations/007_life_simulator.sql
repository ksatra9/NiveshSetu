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
