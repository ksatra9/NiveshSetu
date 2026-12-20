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
    CONSTRAINT fk_vi_wallet_owner FOREIGN KEY (wallet_id, user_id)
        REFERENCES public.virtual_wallets(id, user_id) ON DELETE CASCADE
);

-- Table 24: virtual_wallet_ledger (append-only)
CREATE TABLE IF NOT EXISTS public.virtual_wallet_ledger (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    wallet_id UUID NOT NULL,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    transaction_id UUID REFERENCES public.transactions(id) ON DELETE SET NULL,
    investment_id UUID REFERENCES public.virtual_investments(id) ON DELETE SET NULL,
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
    CONSTRAINT uq_vwl_wallet_idempotency UNIQUE (wallet_id, idempotency_key)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_vwl_no_duplicate_roundup
    ON public.virtual_wallet_ledger (wallet_id, transaction_id)
    WHERE entry_type = 'roundup_credit' AND transaction_id IS NOT NULL;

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
