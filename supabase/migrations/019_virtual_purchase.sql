-- Serialize retries with the existing wallet lock. A failed debit rolls back the holding.
CREATE OR REPLACE FUNCTION public.invest_virtual_atomic(
    p_user_id UUID, p_wallet_id UUID, p_key TEXT, p_amount NUMERIC,
    p_asset TEXT, p_name TEXT, p_price NUMERIC
) RETURNS public.virtual_wallet_ledger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
    previous public.virtual_wallet_ledger;
    holding UUID;
BEGIN
    PERFORM 1 FROM public.virtual_wallets
        WHERE id = p_wallet_id AND user_id = p_user_id FOR UPDATE;
    IF NOT FOUND OR p_amount <= 0 OR p_price <= 0 OR round(p_amount,2) <> p_amount THEN
        RAISE EXCEPTION 'Invalid virtual purchase';
    END IF;
    SELECT * INTO previous FROM public.virtual_wallet_ledger
        WHERE wallet_id = p_wallet_id AND idempotency_key = p_key;
    IF FOUND THEN
        RETURN previous;
    END IF;
    INSERT INTO public.virtual_investments
        (user_id,wallet_id,asset_type,asset_name,invested_amount,virtual_units,purchase_price,current_price,current_value)
        VALUES (p_user_id,p_wallet_id,p_asset,p_name,p_amount,p_amount/p_price,p_price,p_price,p_amount)
        RETURNING id INTO holding;
    RETURN public.record_virtual_wallet_entry(p_wallet_id,p_user_id,'virtual_investment',
        -p_amount,p_key,NULL,holding,jsonb_build_object('asset_type',p_asset));
END;
$$;
REVOKE ALL ON FUNCTION public.invest_virtual_atomic FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.invest_virtual_atomic TO service_role;
