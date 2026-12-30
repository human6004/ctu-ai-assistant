CREATE TABLE IF NOT EXISTS app.data_snapshots (
    snapshot_id uuid PRIMARY KEY,
    snapshot_hash text NOT NULL CHECK (snapshot_hash ~ '^[0-9a-f]{64}$')
);

-- Provisioned by the operator. No input or target enabled by default.
CREATE TABLE IF NOT EXISTS app.build_settings (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    active_target text CHECK (active_target IN ('neo4j-blue', 'neo4j-green')),
    active_release uuid,
    CHECK ((active_target IS NULL) = (active_release IS NULL)),
    version text NOT NULL CHECK (version <> '')
);

CREATE TABLE IF NOT EXISTS app.build_jobs (
    job_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    snapshot_id uuid NOT NULL REFERENCES app.data_snapshots,
    snapshot_hash text NOT NULL,
    target text NOT NULL CHECK (target IN ('neo4j-blue', 'neo4j-green')),
    version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    state text NOT NULL DEFAULT 'Draft' CHECK (state IN ('Draft', 'Validated', 'Failed')),
    progress text NOT NULL DEFAULT 'queued' CHECK (progress IN ('queued', 'checking', 'finished')),
    report jsonb
);

CREATE UNIQUE INDEX IF NOT EXISTS one_draft_per_target ON app.build_jobs(target)
    WHERE state = 'Draft';

GRANT SELECT ON app.data_snapshots, app.build_settings TO ctu_api;
GRANT INSERT (snapshot_id, snapshot_hash, target, version),
      SELECT (job_id, state, progress, report) ON app.build_jobs TO ctu_api;

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='ctu_builder') THEN
        CREATE ROLE ctu_builder NOLOGIN;
    END IF;
END $$;

GRANT USAGE ON SCHEMA app TO ctu_builder;
GRANT SELECT (job_id, created_at, state, progress, snapshot_hash, version),
      UPDATE (progress, state, report) ON app.build_jobs TO ctu_builder;
