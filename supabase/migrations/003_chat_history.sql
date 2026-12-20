-- Migration 003: Tables 17 (conversations) and 18 (chat_messages)
-- Persistent ChatGPT-style conversation history without RAG or vector embeddings.

CREATE TABLE IF NOT EXISTS public.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'New Conversation',
    language TEXT NOT NULL DEFAULT 'en'
        CHECK (language IN ('en', 'hi', 'mr', 'hinglish')),
    active_feature TEXT,
    context_summary TEXT,
    session_context JSONB NOT NULL DEFAULT '{}'::JSONB
        CHECK (jsonb_typeof(session_context) = 'object'),
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_conversations_id_user UNIQUE (id, user_id)
);

CREATE TABLE IF NOT EXISTS public.chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    sequence_number BIGINT NOT NULL CHECK (sequence_number > 0),
    client_message_id UUID,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'tool')),
    content TEXT NOT NULL DEFAULT '',
    message_type TEXT NOT NULL DEFAULT 'text'
        CHECK (message_type IN ('text', 'voice', 'interactive', 'simulation', 'assessment')),
    language TEXT NOT NULL DEFAULT 'en'
        CHECK (language IN ('en', 'hi', 'mr', 'hinglish')),
    original_text TEXT,
    translated_text TEXT,
    audio_storage_path TEXT,
    components JSONB NOT NULL DEFAULT '[]'::JSONB
        CHECK (
            jsonb_typeof(components) = 'array'
            AND components::TEXT !~* '<\s*script'
            AND components::TEXT !~* 'javascript\s*:'
        ),
    suggested_questions JSONB NOT NULL DEFAULT '[]'::JSONB
        CHECK (jsonb_typeof(suggested_questions) = 'array'),
    warnings JSONB NOT NULL DEFAULT '[]'::JSONB
        CHECK (jsonb_typeof(warnings) = 'array'),
    feature_type TEXT,
    model_name TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::JSONB
        CHECK (jsonb_typeof(metadata) = 'object'),
    status TEXT NOT NULL DEFAULT 'completed'
        CHECK (status IN ('pending', 'streaming', 'completed', 'failed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_chat_messages_conv_seq UNIQUE (conversation_id, sequence_number)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_chat_messages_conv_client_msg
    ON public.chat_messages (conversation_id, client_message_id)
    WHERE client_message_id IS NOT NULL;

COMMENT ON COLUMN public.chat_messages.audio_storage_path IS 'Private Supabase Storage path only; never store raw audio base64 in PostgreSQL.';
