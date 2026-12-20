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
