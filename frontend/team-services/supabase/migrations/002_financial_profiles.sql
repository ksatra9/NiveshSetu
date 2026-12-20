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

COMMENT ON COLUMN public.financial_profiles.cash_savings IS 'Liquid non-emergency cash; excludes emergency_fund to avoid double counting.';
