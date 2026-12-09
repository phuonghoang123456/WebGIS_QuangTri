-- Run as the database owner, after taking a backup.
-- Does not drop historical articles.

BEGIN;

CREATE TABLE IF NOT EXISTS public.comparisons (
    id VARCHAR(36) PRIMARY KEY,

    user_id BIGINT NOT NULL
        REFERENCES public.users(id)
        ON DELETE CASCADE,

    created_at TIMESTAMPTZ NOT NULL
        DEFAULT now(),

    result JSON NOT NULL,

    reference_result JSON,

    assessment JSON,

    evidence_version INTEGER NOT NULL DEFAULT 1,

    ai_started_at TIMESTAMPTZ,

    ai_request_id VARCHAR(36)
);

CREATE INDEX IF NOT EXISTS ix_comparisons_user_id
    ON public.comparisons(user_id);

CREATE INDEX IF NOT EXISTS ix_comparisons_created_at
    ON public.comparisons(created_at);


ALTER TABLE public.usage_events
    DROP CONSTRAINT IF EXISTS usage_events_analysis_type_check;

ALTER TABLE public.usage_events
    ADD CONSTRAINT usage_events_analysis_type_check
    CHECK (
        analysis_type IN (
            'ndvi',
            'lst',
            'tvdi',
            'climate',
            'comparison'
        )
    );


DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'webgis_app'
    ) THEN
        GRANT SELECT, INSERT, UPDATE, DELETE
        ON public.comparisons
        TO webgis_app;
    END IF;
END
$$;

COMMIT;