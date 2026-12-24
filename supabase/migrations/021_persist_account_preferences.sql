-- Add account-level language and theme settings for the authenticated app.
-- Safe for existing rows: new theme values default to light and the language
-- check is widened without changing any stored financial data.
BEGIN;

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS theme_preference TEXT NOT NULL DEFAULT 'light';

ALTER TABLE public.profiles
    DROP CONSTRAINT IF EXISTS profiles_preferred_language_check;

ALTER TABLE public.profiles
    ADD CONSTRAINT profiles_preferred_language_check
    CHECK (preferred_language IN (
        'en', 'hi', 'hinglish', 'mr', 'gu', 'ta', 'bn', 'te', 'kn', 'ml', 'pa', 'od'
    ));

ALTER TABLE public.profiles
    DROP CONSTRAINT IF EXISTS profiles_theme_preference_check;

ALTER TABLE public.profiles
    ADD CONSTRAINT profiles_theme_preference_check
    CHECK (theme_preference IN ('light', 'dark'));

-- Keep signup-trigger profile creation in sync with the app's supported locale
-- list so registration in a regional language does not silently become English.
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.profiles (id, full_name, preferred_language, is_demo_user)
    VALUES (
        NEW.id,
        COALESCE(NEW.raw_user_meta_data->>'full_name', ''),
        CASE
            WHEN NEW.raw_user_meta_data->>'preferred_language' IN (
                'en', 'hi', 'hinglish', 'mr', 'gu', 'ta', 'bn', 'te', 'kn', 'ml', 'pa', 'od'
            ) THEN NEW.raw_user_meta_data->>'preferred_language'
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

COMMIT;
