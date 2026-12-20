-- Migration 005: Table 5 (learning_paths) and Table 6 (learning_progress)

CREATE TABLE IF NOT EXISTS public.learning_paths (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    path_title TEXT NOT NULL,
    knowledge_level TEXT NOT NULL CHECK (knowledge_level IN ('beginner', 'intermediate', 'advanced')),
    ordered_lesson_ids UUID[] NOT NULL DEFAULT ARRAY[]::UUID[],
    current_lesson_id UUID REFERENCES public.financial_lessons(id) ON DELETE SET NULL,
    learning_objectives JSONB NOT NULL DEFAULT '[]'::JSONB,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'archived')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_learning_paths_id_user UNIQUE (id, user_id)
);

CREATE TABLE IF NOT EXISTS public.learning_progress (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    learning_path_id UUID NOT NULL,
    lesson_id UUID NOT NULL REFERENCES public.financial_lessons(id) ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'not_started'
        CHECK (status IN ('not_started', 'in_progress', 'completed')),
    completion_percentage INTEGER NOT NULL DEFAULT 0
        CHECK (completion_percentage >= 0 AND completion_percentage <= 100),
    assessment_score NUMERIC(5,2)
        CHECK (assessment_score IS NULL OR (assessment_score >= 0 AND assessment_score <= 100)),
    attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
    knowledge_gaps TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_lp_path_owner FOREIGN KEY (learning_path_id, user_id)
        REFERENCES public.learning_paths(id, user_id) ON DELETE CASCADE,
    CONSTRAINT uq_learning_progress_path_lesson UNIQUE (learning_path_id, lesson_id)
);
