-- Migration 016: Database functions and triggers
-- Uses SECURITY INVOKER wherever possible; SECURITY DEFINER functions strictly
-- lock search_path = public and enforce explicit authorization checks.

-- 1. Automatic updated_at maintenance
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'profiles', 'financial_profiles', 'conversations', 'chat_messages',
        'financial_lessons', 'learning_paths', 'learning_progress',
        'simulations', 'financial_goals', 'virtual_wallets',
        'virtual_investments', 'adaptive_sip_plans'
    ] LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_updated_at ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON public.%I
             FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();',
            tbl, tbl
        );
    END LOOP;
END;
$$;

-- 2. Auto-create profile row after Supabase Auth signup
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.profiles (id, full_name, preferred_language, is_demo_user)
    VALUES (
        NEW.id,
        COALESCE(NEW.raw_user_meta_data->>'full_name', ''),
        CASE
            WHEN NEW.raw_user_meta_data->>'preferred_language' IN ('en', 'hi', 'mr', 'hinglish')
            THEN NEW.raw_user_meta_data->>'preferred_language'
            ELSE 'en'
        END,
        FALSE
    )
    ON CONFLICT (id) DO NOTHING;

    INSERT INTO public.virtual_wallets (user_id, virtual_cash_balance, total_virtual_contributions)
    VALUES (NEW.id, 0.00, 0.00)
    ON CONFLICT (user_id) DO NOTHING;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- 3. Prevent authenticated clients from mutating server-controlled profile attributes
CREATE OR REPLACE FUNCTION public.protect_profile_server_fields()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    IF current_setting('role', TRUE) IN ('authenticated', 'anon') THEN
        IF NEW.id <> OLD.id OR NEW.is_demo_user <> OLD.is_demo_user THEN
            RAISE EXCEPTION 'Cannot modify server-controlled profile fields.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_profiles_protect_fields ON public.profiles;
CREATE TRIGGER trg_profiles_protect_fields
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.protect_profile_server_fields();

-- 4. Validate all ordered_lesson_ids in learning_paths exist in financial_lessons
CREATE OR REPLACE FUNCTION public.validate_learning_path_lessons()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    missing_count INTEGER;
BEGIN
    IF array_length(NEW.ordered_lesson_ids, 1) IS NULL THEN
        RETURN NEW;
    END IF;
    SELECT COUNT(*) INTO missing_count
    FROM unnest(NEW.ordered_lesson_ids) AS lid
    LEFT JOIN public.financial_lessons fl ON fl.id = lid
    WHERE fl.id IS NULL;

    IF missing_count > 0 THEN
        RAISE EXCEPTION 'learning_paths contains % non-existent lesson ID(s).', missing_count;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_learning_paths_validate_lessons ON public.learning_paths;
CREATE TRIGGER trg_learning_paths_validate_lessons
    BEFORE INSERT OR UPDATE OF ordered_lesson_ids ON public.learning_paths
    FOR EACH ROW EXECUTE FUNCTION public.validate_learning_path_lessons();

-- 5. Enforce cross-table conversation ownership on child records
CREATE OR REPLACE FUNCTION public.enforce_cross_table_ownership()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
    conv_owner UUID;
BEGIN
    IF NEW.conversation_id IS NOT NULL THEN
        SELECT user_id INTO conv_owner FROM public.conversations WHERE id = NEW.conversation_id;
        IF conv_owner IS NULL OR conv_owner <> NEW.user_id THEN
            RAISE EXCEPTION 'Cross-table ownership violation: conversation does not belong to user.';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'investment_fears', 'simulations', 'life_simulation_sessions',
        'scam_attempts', 'financial_insights', 'assessment_sessions'
    ] LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_conv_owner ON public.%I;', tbl, tbl);
        EXECUTE format(
            'CREATE TRIGGER trg_%I_conv_owner BEFORE INSERT OR UPDATE OF conversation_id, user_id
             ON public.%I FOR EACH ROW EXECUTE FUNCTION public.enforce_cross_table_ownership();',
            tbl, tbl
        );
    END LOOP;
END;
$$;

-- 6. Bump conversations.updated_at when a chat message is inserted
CREATE OR REPLACE FUNCTION public.bump_conversation_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    UPDATE public.conversations SET updated_at = NOW() WHERE id = NEW.conversation_id;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_chat_messages_bump_conv ON public.chat_messages;
CREATE TRIGGER trg_chat_messages_bump_conv
    AFTER INSERT ON public.chat_messages
    FOR EACH ROW EXECUTE FUNCTION public.bump_conversation_updated_at();

-- 7. Enforce append-only virtual_wallet_ledger (block UPDATE and DELETE)
CREATE OR REPLACE FUNCTION public.prevent_ledger_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
BEGIN
    RAISE EXCEPTION 'virtual_wallet_ledger is append-only; UPDATE and DELETE are forbidden.';
END;
$$;

DROP TRIGGER IF EXISTS trg_vwl_immutable ON public.virtual_wallet_ledger;
CREATE TRIGGER trg_vwl_immutable
    BEFORE UPDATE OR DELETE ON public.virtual_wallet_ledger
    FOR EACH ROW EXECUTE FUNCTION public.prevent_ledger_mutation();

-- 8. Atomic chat message append with concurrency-safe sequence allocation & idempotency
CREATE OR REPLACE FUNCTION public.append_chat_message_atomic(
    p_conversation_id UUID,
    p_role TEXT,
    p_content TEXT,
    p_message_type TEXT DEFAULT 'text',
    p_language TEXT DEFAULT 'en',
    p_client_message_id UUID DEFAULT NULL,
    p_original_text TEXT DEFAULT NULL,
    p_translated_text TEXT DEFAULT NULL,
    p_audio_storage_path TEXT DEFAULT NULL,
    p_components JSONB DEFAULT '[]'::JSONB,
    p_suggested_questions JSONB DEFAULT '[]'::JSONB,
    p_warnings JSONB DEFAULT '[]'::JSONB,
    p_feature_type TEXT DEFAULT NULL,
    p_model_name TEXT DEFAULT NULL,
    p_metadata JSONB DEFAULT '{}'::JSONB,
    p_status TEXT DEFAULT 'completed'
)
RETURNS public.chat_messages
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_existing public.chat_messages;
    v_next_seq BIGINT;
    v_inserted public.chat_messages;
BEGIN
    -- Lock the conversation row to serialize sequence numbering per conversation
    PERFORM 1 FROM public.conversations WHERE id = p_conversation_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Conversation % not found.', p_conversation_id;
    END IF;

    IF p_client_message_id IS NOT NULL THEN
        SELECT * INTO v_existing
        FROM public.chat_messages
        WHERE conversation_id = p_conversation_id
          AND client_message_id = p_client_message_id;
        IF FOUND THEN
            RETURN v_existing;
        END IF;
    END IF;

    SELECT COALESCE(MAX(sequence_number), 0) + 1 INTO v_next_seq
    FROM public.chat_messages
    WHERE conversation_id = p_conversation_id;

    INSERT INTO public.chat_messages (
        conversation_id, sequence_number, client_message_id, role, content,
        message_type, language, original_text, translated_text, audio_storage_path,
        components, suggested_questions, warnings, feature_type, model_name,
        metadata, status
    ) VALUES (
        p_conversation_id, v_next_seq, p_client_message_id, p_role, p_content,
        p_message_type, p_language, p_original_text, p_translated_text, p_audio_storage_path,
        p_components, p_suggested_questions, p_warnings, p_feature_type, p_model_name,
        p_metadata, p_status
    )
    RETURNING * INTO v_inserted;

    RETURN v_inserted;
END;
$$;

-- 9. Atomic virtual wallet balance update + append-only ledger insert
CREATE OR REPLACE FUNCTION public.record_virtual_wallet_entry(
    p_wallet_id UUID,
    p_user_id UUID,
    p_entry_type TEXT,
    p_amount NUMERIC(14,2),
    p_idempotency_key TEXT,
    p_transaction_id UUID DEFAULT NULL,
    p_investment_id UUID DEFAULT NULL,
    p_metadata JSONB DEFAULT '{}'::JSONB
)
RETURNS public.virtual_wallet_ledger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_wallet public.virtual_wallets;
    v_existing public.virtual_wallet_ledger;
    v_new_balance NUMERIC(14,2);
    v_new_contrib NUMERIC(14,2);
    v_entry public.virtual_wallet_ledger;
BEGIN
    SELECT * INTO v_wallet
    FROM public.virtual_wallets
    WHERE id = p_wallet_id AND user_id = p_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Virtual wallet not found or unauthorized.';
    END IF;

    SELECT * INTO v_existing
    FROM public.virtual_wallet_ledger
    WHERE wallet_id = p_wallet_id AND idempotency_key = p_idempotency_key;
    IF FOUND THEN
        RETURN v_existing;
    END IF;

    v_new_balance := v_wallet.virtual_cash_balance + p_amount;
    IF v_new_balance < 0 THEN
        RAISE EXCEPTION 'Insufficient virtual wallet balance (available: %, delta: %).',
            v_wallet.virtual_cash_balance, p_amount;
    END IF;

    v_new_contrib := v_wallet.total_virtual_contributions +
        CASE WHEN p_entry_type IN ('roundup_credit', 'virtual_deposit') AND p_amount > 0 THEN p_amount ELSE 0 END;

    UPDATE public.virtual_wallets
    SET virtual_cash_balance = v_new_balance,
        total_virtual_contributions = v_new_contrib
    WHERE id = p_wallet_id;

    INSERT INTO public.virtual_wallet_ledger (
        wallet_id, user_id, transaction_id, investment_id,
        entry_type, amount, balance_after, idempotency_key, metadata
    ) VALUES (
        p_wallet_id, p_user_id, p_transaction_id, p_investment_id,
        p_entry_type, p_amount, v_new_balance, p_idempotency_key, p_metadata
    )
    RETURNING * INTO v_entry;

    RETURN v_entry;
END;
$$;

-- 10. Atomic life simulation decision processing with optimistic version check
CREATE OR REPLACE FUNCTION public.apply_life_simulation_decision_atomic(
    p_session_id UUID,
    p_user_id UUID,
    p_expected_version INTEGER,
    p_month_number INTEGER,
    p_scenario_title TEXT,
    p_scenario_description TEXT,
    p_available_options JSONB,
    p_selected_option TEXT,
    p_state_after JSONB,
    p_financial_impact JSONB,
    p_ai_feedback TEXT,
    p_learning_outcome TEXT,
    p_idempotency_key TEXT,
    p_next_scenario JSONB DEFAULT NULL
)
RETURNS public.life_simulation_decisions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_session public.life_simulation_sessions;
    v_existing public.life_simulation_decisions;
    v_before JSONB;
    v_decision public.life_simulation_decisions;
    v_next_month INTEGER;
    v_status TEXT;
BEGIN
    SELECT * INTO v_session
    FROM public.life_simulation_sessions
    WHERE id = p_session_id AND user_id = p_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Life simulation session not found or unauthorized.';
    END IF;

    SELECT * INTO v_existing
    FROM public.life_simulation_decisions
    WHERE session_id = p_session_id AND idempotency_key = p_idempotency_key;
    IF FOUND THEN
        RETURN v_existing;
    END IF;

    IF v_session.status <> 'active' THEN
        RAISE EXCEPTION 'Life simulation session is not active.';
    END IF;

    IF v_session.state_version <> p_expected_version THEN
        RAISE EXCEPTION 'Concurrent state modification detected (expected version %, actual %).',
            p_expected_version, v_session.state_version;
    END IF;

    v_before := jsonb_build_object(
        'virtual_income', v_session.virtual_income,
        'virtual_expenses', v_session.virtual_expenses,
        'virtual_cash', v_session.virtual_cash,
        'virtual_emergency_fund', v_session.virtual_emergency_fund,
        'virtual_investments', v_session.virtual_investments,
        'virtual_debt', v_session.virtual_debt,
        'current_month', v_session.current_month
    );

    v_next_month := LEAST(12, p_month_number + 1);
    v_status := CASE WHEN p_month_number >= 12 THEN 'completed' ELSE 'active' END;

    INSERT INTO public.life_simulation_decisions (
        session_id, month_number, scenario_title, scenario_description,
        available_options, selected_option, state_before, state_after,
        financial_impact, ai_feedback, learning_outcome, idempotency_key
    ) VALUES (
        p_session_id, p_month_number, p_scenario_title, p_scenario_description,
        p_available_options, p_selected_option, v_before, p_state_after,
        p_financial_impact, p_ai_feedback, p_learning_outcome, p_idempotency_key
    )
    RETURNING * INTO v_decision;

    UPDATE public.life_simulation_sessions
    SET current_month = v_next_month,
        virtual_income = COALESCE((p_state_after->>'virtual_income')::NUMERIC(14,2), virtual_income),
        virtual_expenses = COALESCE((p_state_after->>'virtual_expenses')::NUMERIC(14,2), virtual_expenses),
        virtual_cash = COALESCE((p_state_after->>'virtual_cash')::NUMERIC(14,2), virtual_cash),
        virtual_emergency_fund = COALESCE((p_state_after->>'virtual_emergency_fund')::NUMERIC(14,2), virtual_emergency_fund),
        virtual_investments = COALESCE((p_state_after->>'virtual_investments')::NUMERIC(14,2), virtual_investments),
        virtual_debt = COALESCE((p_state_after->>'virtual_debt')::NUMERIC(14,2), virtual_debt),
        current_scenario = p_next_scenario,
        state_version = state_version + 1,
        status = v_status,
        completed_at = CASE WHEN v_status = 'completed' THEN NOW() ELSE NULL END
    WHERE id = p_session_id;

    RETURN v_decision;
END;
$$;

-- 11. Safe assessment score recalculation (backend-only)
CREATE OR REPLACE FUNCTION public.recalculate_assessment_session_score(p_session_id UUID)
RETURNS public.assessment_sessions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    v_total INTEGER;
    v_correct INTEGER;
    v_score NUMERIC(5,2);
    v_updated public.assessment_sessions;
BEGIN
    SELECT COUNT(*), COUNT(*) FILTER (WHERE is_correct)
    INTO v_total, v_correct
    FROM public.assessment_answers
    WHERE session_id = p_session_id;

    v_score := CASE WHEN v_total > 0 THEN ROUND((v_correct::NUMERIC / v_total::NUMERIC) * 100.0, 2) ELSE 0.00 END;

    UPDATE public.assessment_sessions
    SET total_questions = GREATEST(total_questions, v_total),
        correct_answers = v_correct,
        score = v_score
    WHERE id = p_session_id
    RETURNING * INTO v_updated;

    RETURN v_updated;
END;
$$;

-- 12. User-owned data deletion workflow (preserves auth.users row until Auth deletion)
CREATE OR REPLACE FUNCTION public.delete_user_owned_data(p_user_id UUID)
RETURNS VOID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    IF current_setting('role', TRUE) IN ('authenticated', 'anon') AND auth.uid() <> p_user_id THEN
        RAISE EXCEPTION 'Unauthorized data deletion attempt.';
    END IF;

    DELETE FROM public.conversations WHERE user_id = p_user_id;
    DELETE FROM public.investment_fears WHERE user_id = p_user_id;
    DELETE FROM public.learning_paths WHERE user_id = p_user_id;
    DELETE FROM public.simulations WHERE user_id = p_user_id;
    DELETE FROM public.life_simulation_sessions WHERE user_id = p_user_id;
    DELETE FROM public.scam_attempts WHERE user_id = p_user_id;
    DELETE FROM public.financial_goals WHERE user_id = p_user_id;
    DELETE FROM public.financial_insights WHERE user_id = p_user_id;
    DELETE FROM public.assessment_sessions WHERE user_id = p_user_id;
    DELETE FROM public.transactions WHERE user_id = p_user_id;
    DELETE FROM public.financial_readiness_history WHERE user_id = p_user_id;
    DELETE FROM public.adaptive_sip_plans WHERE user_id = p_user_id;
    DELETE FROM public.financial_analytics_snapshots WHERE user_id = p_user_id;
    DELETE FROM public.financial_profiles WHERE user_id = p_user_id;
END;
$$;

-- Lock down SECURITY DEFINER RPC execution to service_role only (except user-scoped deletion)
REVOKE ALL ON FUNCTION public.append_chat_message_atomic FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.record_virtual_wallet_entry FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.apply_life_simulation_decision_atomic FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.recalculate_assessment_session_score FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.delete_user_owned_data FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.append_chat_message_atomic TO service_role;
GRANT EXECUTE ON FUNCTION public.record_virtual_wallet_entry TO service_role;
GRANT EXECUTE ON FUNCTION public.apply_life_simulation_decision_atomic TO service_role;
GRANT EXECUTE ON FUNCTION public.recalculate_assessment_session_score TO service_role;
GRANT EXECUTE ON FUNCTION public.delete_user_owned_data TO authenticated, service_role;
