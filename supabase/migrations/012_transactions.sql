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
    CONSTRAINT chk_notification_never_verified
        CHECK (NOT (source = 'paytm_notification' AND is_verified = TRUE))
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_transactions_user_source_ext_id
    ON public.transactions (user_id, source, external_event_id)
    WHERE external_event_id IS NOT NULL;
