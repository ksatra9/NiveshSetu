-- Migration 018: Private Supabase Storage buckets and user-scoped RLS policies
-- Object path convention: {user_id}/{conversation_id}/{file_id}

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    (
        'voice-recordings',
        'voice-recordings',
        FALSE,
        10485760,
        ARRAY['audio/wav', 'audio/mpeg', 'audio/webm', 'audio/ogg', 'audio/mp4', 'audio/aac']
    ),
    (
        'generated-audio',
        'generated-audio',
        FALSE,
        10485760,
        ARRAY['audio/wav', 'audio/mpeg', 'audio/ogg']
    ),
    (
        'financial-reports',
        'financial-reports',
        FALSE,
        10485760,
        ARRAY['application/pdf', 'application/json', 'text/csv']
    )
ON CONFLICT (id) DO UPDATE SET
    public = FALSE,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

-- Enforce private user-scoped folder access: first path segment MUST match auth.uid()
DROP POLICY IF EXISTS niveshsetu_storage_select_own ON storage.objects;
CREATE POLICY niveshsetu_storage_select_own
    ON storage.objects FOR SELECT TO authenticated
    USING (
        bucket_id IN ('voice-recordings', 'generated-audio', 'financial-reports')
        AND (storage.foldername(name))[1] = auth.uid()::TEXT
    );

DROP POLICY IF EXISTS niveshsetu_storage_insert_own ON storage.objects;
CREATE POLICY niveshsetu_storage_insert_own
    ON storage.objects FOR INSERT TO authenticated
    WITH CHECK (
        bucket_id IN ('voice-recordings', 'generated-audio', 'financial-reports')
        AND (storage.foldername(name))[1] = auth.uid()::TEXT
    );

DROP POLICY IF EXISTS niveshsetu_storage_delete_own ON storage.objects;
CREATE POLICY niveshsetu_storage_delete_own
    ON storage.objects FOR DELETE TO authenticated
    USING (
        bucket_id IN ('voice-recordings', 'generated-audio', 'financial-reports')
        AND (storage.foldername(name))[1] = auth.uid()::TEXT
    );
