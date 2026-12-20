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
