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
