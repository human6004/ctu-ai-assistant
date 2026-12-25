GRANT SELECT (target,report) ON app.build_jobs TO ctu_builder;
ALTER TABLE app.build_jobs
    ADD COLUMN IF NOT EXISTS staging jsonb,
    ADD COLUMN IF NOT EXISTS release_id uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE;
GRANT SELECT (staging,release_id,snapshot_id), UPDATE (staging) ON app.build_jobs TO ctu_builder;
GRANT SELECT (staging) ON app.build_jobs TO ctu_api;

-- Registered by the operator, never by the request or the worker.
CREATE TABLE IF NOT EXISTS app.graph_targets (
    target text PRIMARY KEY CHECK (target IN ('neo4j-blue','neo4j-green')),
    database_id text UNIQUE NOT NULL,
    job_id uuid REFERENCES app.build_jobs ON DELETE SET NULL
);

-- Coordinate reassignment, activation and new readers with the session GraphLock.
-- Fail fast so an enqueue cannot block a Web transaction during a build.
CREATE OR REPLACE FUNCTION app.guard_graph_target() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE destination text;
BEGIN
    IF TG_TABLE_NAME = 'runs' THEN
        SELECT target INTO destination FROM app.build_jobs WHERE release_id=NEW.release_id;
    ELSIF TG_TABLE_NAME = 'build_settings' THEN
        destination := NEW.active_target;
    ELSIF TG_OP = 'DELETE' THEN
        destination := OLD.target;
    ELSE
        destination := NEW.target;
    END IF;
    IF destination IS NOT NULL AND NOT pg_try_advisory_xact_lock_shared(707,hashtext(destination)) THEN
        RAISE unique_violation USING MESSAGE = 'staging busy';
    END IF;
    IF TG_TABLE_NAME = 'build_jobs' THEN
        IF EXISTS (SELECT FROM app.graph_targets WHERE target=destination)
           AND NOT EXISTS (SELECT FROM app.writable_graphs WHERE target=destination) THEN
            RAISE unique_violation USING MESSAGE = 'graph still in use';
        END IF;
        UPDATE app.graph_targets SET job_id=NEW.job_id WHERE target=destination;
    END IF;
    RETURN COALESCE(NEW,OLD);
END $$;

CREATE OR REPLACE TRIGGER assign_graph AFTER INSERT ON app.build_jobs
    FOR EACH ROW EXECUTE FUNCTION app.guard_graph_target();
CREATE OR REPLACE TRIGGER protect_graph BEFORE UPDATE OR DELETE ON app.graph_targets
    FOR EACH ROW EXECUTE FUNCTION app.guard_graph_target();
CREATE OR REPLACE TRIGGER protect_active BEFORE INSERT OR UPDATE OF active_target ON app.build_settings
    FOR EACH ROW EXECUTE FUNCTION app.guard_graph_target();
CREATE OR REPLACE TRIGGER protect_reader BEFORE INSERT OR UPDATE OF release_id,execution ON app.runs
    FOR EACH ROW WHEN (NEW.release_id IS NOT NULL AND NEW.execution='running')
    EXECUTE FUNCTION app.guard_graph_target();

-- A cancelled producer can still be unwinding its last graph read.
ALTER TABLE app.runs ADD COLUMN IF NOT EXISTS draining boolean NOT NULL DEFAULT false;
GRANT UPDATE (draining) ON app.runs TO ctu_api;

-- Only expose eligible targets. Builder cannot read runs or the active connection.
CREATE OR REPLACE VIEW app.writable_graphs AS
SELECT t.job_id,t.target,t.database_id
FROM app.graph_targets t CROSS JOIN app.build_settings s
WHERE t.target IS DISTINCT FROM s.active_target
  AND NOT EXISTS (
    SELECT FROM app.runs r JOIN app.build_jobs j USING (release_id)
    WHERE j.target=t.target AND (r.execution='running' OR r.draining)
  );
GRANT SELECT ON app.writable_graphs TO ctu_builder;

ALTER TABLE app.build_settings ADD COLUMN IF NOT EXISTS embedding jsonb;
ALTER TABLE app.build_jobs ADD COLUMN IF NOT EXISTS embedding jsonb;
GRANT INSERT (embedding) ON app.build_jobs TO ctu_api;
GRANT SELECT (embedding) ON app.build_jobs TO ctu_builder;

CREATE TABLE IF NOT EXISTS app.vector_cache (
    cache_key text PRIMARY KEY,
    file_hash text NOT NULL
);
GRANT SELECT, INSERT, UPDATE(file_hash) ON app.vector_cache TO ctu_builder;

ALTER TABLE app.build_jobs DROP CONSTRAINT IF EXISTS build_jobs_progress_check;
ALTER TABLE app.build_jobs ADD CONSTRAINT build_jobs_progress_check
    CHECK (progress IN ('queued','checking','finished','embedding','writing'));
