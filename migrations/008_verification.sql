ALTER TABLE app.build_jobs DROP CONSTRAINT IF EXISTS build_jobs_state_check;
ALTER TABLE app.build_jobs ADD CONSTRAINT build_jobs_state_check
    CHECK (state IN ('Draft','Validated','Planned','Writing','Readback','Verified','Approved','Active','Retired','Failed'));

-- The worker compares immutable manifests. No active credentials or graph access.
CREATE OR REPLACE VIEW app.release_baseline AS
SELECT s.active_release, j.staging->>'manifest_hash' AS manifest_hash
FROM app.build_settings s LEFT JOIN app.build_jobs j ON j.release_id=s.active_release;

GRANT SELECT ON app.release_baseline TO ctu_builder;

-- ctu_builder updates build progress, never an approval or a finished release.
CREATE OR REPLACE FUNCTION app.guard_release() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
    IF OLD.state IN ('Verified','Approved','Active','Retired','Failed') OR NEW.state IN ('Approved','Active','Retired')
       OR NEW.staging ?| ARRAY['approved_by','approved_at','history','needs_review']
       OR (NEW.state='Verified' AND OLD.state<>'Readback') THEN
        RAISE insufficient_privilege USING MESSAGE='release is not writable';
    END IF;
    RETURN NEW;
END $$;

CREATE OR REPLACE TRIGGER guard_release BEFORE UPDATE ON app.build_jobs
    FOR EACH ROW WHEN (current_user='ctu_builder') EXECUTE FUNCTION app.guard_release();

-- Validate the report in the same transaction as approval, activation or rollback.
CREATE OR REPLACE FUNCTION app.release_checked(checks jsonb) RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
    SELECT CASE WHEN jsonb_typeof(checks) = 'object' THEN
        coalesce(checks->'version'->>'status' = 'passed', false)
        AND checks ?& ARRAY['version','effects','bases','application','responsibility',
                             'comparison','transition','functions']
        AND (SELECT count(*) = 8 AND bool_and(coalesce(value->>'status','') IN ('passed','not_applicable'))
             FROM jsonb_each(checks))
        ELSE false END
$$;

-- Conditional UPDATE serializes competing approvals. The API gets no general UPDATE.
CREATE OR REPLACE FUNCTION app.approve_release(release uuid, actor uuid) RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog AS $$
    UPDATE app.build_jobs j
    SET state='Approved',
        staging=staging || jsonb_build_object('approved_by',actor,'approved_at',clock_timestamp())
    WHERE release_id=release AND state='Verified'
      AND app.release_checked(j.staging->'verification'->'questions')
      AND EXISTS (SELECT FROM app.users u WHERE u.id=actor AND NOT u.locked
                  AND u.role IN ('LEGAL_OFFICER','ADMIN'))
      -- Wait for an uncommitted reassignment instead of approving a target given away.
      AND EXISTS (SELECT FROM app.graph_targets t WHERE t.job_id=j.job_id FOR SHARE)
    RETURNING job_id
$$;
REVOKE ALL ON FUNCTION app.approve_release(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.approve_release(uuid,uuid) TO ctu_api;
GRANT SELECT (release_id) ON app.build_jobs TO ctu_api;
