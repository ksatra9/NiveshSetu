-- Migration 011: Tables 14 (assessment_questions), 15 (assessment_sessions), 16 (assessment_answers)
-- Correct answers remain backend-only via strict RLS + public view.

CREATE TABLE IF NOT EXISTS public.assessment_questions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lesson_id UUID REFERENCES public.financial_lessons(id) ON DELETE SET NULL,
    topic TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    question_type TEXT NOT NULL CHECK (
        question_type IN ('mcq', 'scenario', 'true_false', 'calculation', 'decision')
    ),
    question TEXT NOT NULL,
    options JSONB,
    correct_answer JSONB NOT NULL,
    explanation TEXT NOT NULL,
    is_reviewed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Public-facing view omitting correct_answer and explanation.
CREATE OR REPLACE VIEW public.assessment_questions_public AS
SELECT
    id,
    lesson_id,
    topic,
    difficulty,
    question_type,
    question,
    options,
    is_reviewed,
    created_at
FROM public.assessment_questions;

CREATE TABLE IF NOT EXISTS public.assessment_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    assessment_type TEXT NOT NULL DEFAULT 'adaptive_literacy',
    difficulty TEXT CHECK (difficulty IS NULL OR difficulty IN ('beginner', 'intermediate', 'advanced')),
    total_questions INTEGER NOT NULL DEFAULT 0 CHECK (total_questions >= 0),
    correct_answers INTEGER NOT NULL DEFAULT 0 CHECK (correct_answers >= 0),
    score NUMERIC(5,2) NOT NULL DEFAULT 0.00 CHECK (score >= 0 AND score <= 100),
    topic_wise_scores JSONB NOT NULL DEFAULT '{}'::JSONB,
    knowledge_gaps TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    ai_feedback TEXT,
    status TEXT NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress', 'completed', 'abandoned')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    CHECK (correct_answers <= total_questions)
);

CREATE TABLE IF NOT EXISTS public.assessment_answers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES public.assessment_sessions(id) ON DELETE CASCADE,
    question_id UUID NOT NULL REFERENCES public.assessment_questions(id) ON DELETE RESTRICT,
    presented_question JSONB NOT NULL DEFAULT '{}'::JSONB,
    user_answer JSONB NOT NULL,
    is_correct BOOLEAN NOT NULL,
    ai_feedback TEXT,
    answered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_assessment_answers_session_question UNIQUE (session_id, question_id)
);
