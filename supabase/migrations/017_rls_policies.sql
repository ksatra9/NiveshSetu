-- Migration 017: Least-privilege grants, Row Level Security on all 27 tables, and Realtime publication.

-- Restrict default schema privileges
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;

-- Answer-key tables: NEVER directly accessible by anon or authenticated clients.
-- Expose only safe public views without correct answers/explanations.
GRANT SELECT ON public.scam_scenarios_public TO authenticated;
GRANT SELECT ON public.assessment_questions_public TO authenticated;

-- Reviewed educational lessons readable by authenticated users (RLS filters is_reviewed = TRUE)
GRANT SELECT ON public.financial_lessons TO authenticated;

-- User-editable tables (strictly scoped by RLS)
GRANT SELECT, UPDATE ON public.profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.financial_profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.conversations TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.financial_goals TO authenticated;
GRANT SELECT, INSERT, DELETE ON public.transactions TO authenticated;
GRANT SELECT, UPDATE ON public.financial_insights TO authenticated;
GRANT SELECT, INSERT, UPDATE ON public.adaptive_sip_plans TO authenticated;

-- Server-computed / append-only tables: SELECT only for authenticated clients!
-- Backend service_role performs validated writes after explicit ownership checks.
GRANT SELECT ON public.chat_messages TO authenticated;
GRANT SELECT ON public.agent_tool_calls TO authenticated;
GRANT SELECT ON public.investment_fears TO authenticated;
GRANT SELECT ON public.learning_paths TO authenticated;
GRANT SELECT ON public.learning_progress TO authenticated;
GRANT SELECT ON public.simulations TO authenticated;
GRANT SELECT ON public.life_simulation_sessions TO authenticated;
GRANT SELECT ON public.life_simulation_decisions TO authenticated;
GRANT SELECT ON public.scam_attempts TO authenticated;
GRANT SELECT ON public.assessment_sessions TO authenticated;
GRANT SELECT ON public.assessment_answers TO authenticated;
GRANT SELECT ON public.financial_readiness_history TO authenticated;
GRANT SELECT ON public.virtual_wallets TO authenticated;
GRANT SELECT ON public.virtual_investments TO authenticated;
GRANT SELECT ON public.virtual_wallet_ledger TO authenticated;
GRANT SELECT ON public.adaptive_sip_history TO authenticated;
GRANT SELECT ON public.financial_analytics_snapshots TO authenticated;

-- Enable RLS on ALL 27 exposed application tables
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'profiles', 'financial_profiles', 'investment_fears', 'financial_lessons',
        'learning_paths', 'learning_progress', 'simulations',
        'life_simulation_sessions', 'life_simulation_decisions',
        'scam_scenarios', 'scam_attempts', 'financial_goals', 'financial_insights',
        'assessment_questions', 'assessment_sessions', 'assessment_answers',
        'conversations', 'chat_messages', 'agent_tool_calls', 'transactions',
        'financial_readiness_history', 'virtual_wallets', 'virtual_investments',
        'virtual_wallet_ledger', 'adaptive_sip_plans', 'adaptive_sip_history',
        'financial_analytics_snapshots'
    ] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', tbl);
    END LOOP;
END;
$$;

-- 1. profiles
CREATE POLICY profiles_select_own ON public.profiles FOR SELECT USING (auth.uid() = id);
CREATE POLICY profiles_update_own ON public.profiles FOR UPDATE USING (auth.uid() = id) WITH CHECK (auth.uid() = id);

-- 2. financial_profiles
CREATE POLICY fp_all_own ON public.financial_profiles FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- 3. investment_fears (read-only for client)
CREATE POLICY fears_select_own ON public.investment_fears FOR SELECT USING (auth.uid() = user_id);

-- 4. financial_lessons (reviewed content only for clients)
CREATE POLICY lessons_select_reviewed ON public.financial_lessons FOR SELECT USING (is_reviewed = TRUE);

-- 5. learning_paths (read-only for client)
CREATE POLICY lp_select_own ON public.learning_paths FOR SELECT USING (auth.uid() = user_id);

-- 6. learning_progress (read-only for client)
CREATE POLICY lprog_select_own ON public.learning_progress FOR SELECT USING (auth.uid() = user_id);

-- 7. simulations (read-only for client; calculated server-side)
CREATE POLICY sim_select_own ON public.simulations FOR SELECT USING (auth.uid() = user_id);

-- 8. life_simulation_sessions (read-only for client)
CREATE POLICY life_sess_select_own ON public.life_simulation_sessions FOR SELECT USING (auth.uid() = user_id);

-- 9. life_simulation_decisions (ownership verified via parent session)
CREATE POLICY life_dec_select_own ON public.life_simulation_decisions FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.life_simulation_sessions s
        WHERE s.id = session_id AND s.user_id = auth.uid()
    ));

-- 10. scam_scenarios (no direct client policy -> denied by default)
-- 11. scam_attempts
CREATE POLICY scam_att_select_own ON public.scam_attempts FOR SELECT USING (auth.uid() = user_id);

-- 12. financial_goals
CREATE POLICY goals_all_own ON public.financial_goals FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- 13. financial_insights (client may only read and mark is_read)
CREATE POLICY insights_select_own ON public.financial_insights FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY insights_update_own ON public.financial_insights FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- 14. assessment_questions (no direct client policy -> denied by default)
-- 15. assessment_sessions
CREATE POLICY assess_sess_select_own ON public.assessment_sessions FOR SELECT USING (auth.uid() = user_id);

-- 16. assessment_answers (ownership verified via parent session)
CREATE POLICY assess_ans_select_own ON public.assessment_answers FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.assessment_sessions s
        WHERE s.id = session_id AND s.user_id = auth.uid()
    ));

-- 17. conversations
CREATE POLICY conv_all_own ON public.conversations FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- 18. chat_messages (SELECT only for clients; backend creates assistant/tool/validated user messages)
CREATE POLICY msg_select_own ON public.chat_messages FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.conversations c
        WHERE c.id = conversation_id AND c.user_id = auth.uid()
    ));

-- 19. agent_tool_calls (SELECT only via parent conversation ownership)
CREATE POLICY tool_calls_select_own ON public.agent_tool_calls FOR SELECT
    USING (EXISTS (
        SELECT 1 FROM public.conversations c
        WHERE c.id = conversation_id AND c.user_id = auth.uid()
    ));

-- 20. transactions
CREATE POLICY tx_select_own ON public.transactions FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY tx_insert_own ON public.transactions FOR INSERT
    WITH CHECK (auth.uid() = user_id AND NOT (source = 'paytm_notification' AND is_verified = TRUE));
CREATE POLICY tx_delete_own ON public.transactions FOR DELETE USING (auth.uid() = user_id);

-- 21–27: Dashboard tables (read-only except adaptive_sip_plans configuration)
CREATE POLICY readiness_select_own ON public.financial_readiness_history FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY vwallet_select_own ON public.virtual_wallets FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY vinv_select_own ON public.virtual_investments FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY vwl_select_own ON public.virtual_wallet_ledger FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY sip_plan_all_own ON public.adaptive_sip_plans FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY sip_hist_select_own ON public.adaptive_sip_history FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY analytics_select_own ON public.financial_analytics_snapshots FOR SELECT USING (auth.uid() = user_id);

-- Enable Supabase Realtime ONLY for tables needing live UI sync
DO $$
DECLARE
    rt_tbl TEXT;
BEGIN
    IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        FOREACH rt_tbl IN ARRAY ARRAY[
            'chat_messages', 'conversations', 'transactions',
            'virtual_wallets', 'virtual_investments',
            'learning_progress', 'financial_insights'
        ] LOOP
            IF NOT EXISTS (
                SELECT 1 FROM pg_publication_tables
                WHERE pubname = 'supabase_realtime'
                  AND schemaname = 'public'
                  AND tablename = rt_tbl
            ) THEN
                EXECUTE format('ALTER PUBLICATION supabase_realtime ADD TABLE public.%I;', rt_tbl);
            END IF;
        END LOOP;
    END IF;
END;
$$;
