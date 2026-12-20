-- Migration 013: Table 19 (agent_tool_calls)
-- Sanitised tool execution audit trail; never stores secrets, tokens, or hidden reasoning.

CREATE TABLE IF NOT EXISTS public.agent_tool_calls (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    message_id UUID REFERENCES public.chat_messages(id) ON DELETE SET NULL,
    tool_call_identifier TEXT NOT NULL,
    tool_name TEXT NOT NULL,
    feature_type TEXT,
    input_parameters JSONB NOT NULL DEFAULT '{}'::JSONB,
    output_result JSONB NOT NULL DEFAULT '{}'::JSONB,
    simulation_id UUID REFERENCES public.simulations(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'completed' CHECK (status IN ('pending', 'running', 'completed', 'failed')),
    execution_time_ms INTEGER CHECK (execution_time_ms IS NULL OR execution_time_ms >= 0),
    error_message TEXT,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);
