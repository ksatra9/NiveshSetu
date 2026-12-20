-- Migration 001: Extensions and Table 1 (profiles)
-- Passwordless user profile linked strictly to Supabase auth.users.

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

COMMENT ON TABLE public.profiles IS 'User profile preferences linked to auth.users; never stores passwords.';
COMMENT ON COLUMN public.profiles.is_demo_user IS 'Server-controlled flag identifying synthetic demo accounts.';
