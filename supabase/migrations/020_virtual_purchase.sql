-- One simulated expense and its round-up share the same wallet lock and transaction.
CREATE OR REPLACE FUNCTION public.virtual_purchase_atomic(p_user_id uuid, p_wallet_id uuid, p_tx jsonb)
RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
    cash numeric;
    cost numeric := (p_tx->>'amount')::numeric;
    bonus numeric := (p_tx->>'virtual_roundup_amount')::numeric;
    event_id text := p_tx->>'external_event_id';
    origin text := p_tx->>'source';
    purchase uuid;
BEGIN
    SELECT virtual_cash_balance INTO STRICT cash FROM public.virtual_wallets
      WHERE id = p_wallet_id AND user_id = p_user_id FOR UPDATE;
    IF EXISTS (SELECT 1 FROM public.transactions WHERE user_id = p_user_id
               AND source = origin AND external_event_id = event_id) THEN
        RETURN 'duplicate';
    END IF;
    IF cash < cost THEN RETURN 'insufficient'; END IF;
    INSERT INTO public.transactions
        (user_id, external_event_id, amount, transaction_type, category, merchant_name,
         payment_method, source, virtual_roundup_amount, is_synthetic, transaction_at)
    VALUES (p_user_id, event_id, cost, 'debit', p_tx->>'category', p_tx->>'merchant_name',
            'virtual_wallet', origin, bonus, origin = 'synthetic',
            coalesce((p_tx->>'transaction_at')::timestamptz, now()))
    RETURNING id INTO purchase;
    PERFORM public.record_virtual_wallet_entry(p_wallet_id,p_user_id,'virtual_adjustment',
        -cost,'expense_' || purchase,purchase,NULL,jsonb_build_object('reason','expense'));
    IF bonus > 0 THEN
        PERFORM public.record_virtual_wallet_entry(p_wallet_id,p_user_id,'roundup_credit',
            bonus,'roundup_' || purchase,purchase,NULL,jsonb_build_object('source',origin));
    END IF;
    RETURN 'created';
END;
$$;
REVOKE ALL ON FUNCTION public.virtual_purchase_atomic FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.virtual_purchase_atomic TO service_role;
