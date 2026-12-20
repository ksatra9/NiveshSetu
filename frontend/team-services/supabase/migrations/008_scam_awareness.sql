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

-- Public-facing view omitting answer key columns.
CREATE OR REPLACE VIEW public.scam_scenarios_public AS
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
