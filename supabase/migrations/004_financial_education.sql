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

COMMENT ON COLUMN public.investment_fears.confidence_score IS 'Uncalibrated AI model estimate (0..1), NOT a validated psychological measurement.';
