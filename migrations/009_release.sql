CREATE UNIQUE INDEX IF NOT EXISTS one_active_release ON app.build_jobs(state) WHERE state='Active';
GRANT SELECT (target,embedding,snapshot_hash) ON app.build_jobs TO ctu_api;
GRANT SELECT ON app.graph_targets TO ctu_api;

-- Read the verified projection through the same pointer, keeping account-only units separate.
CREATE OR REPLACE VIEW app.active_organizations AS
SELECT s.active_release AS release_id, o.org_id, o.name
FROM app.build_settings s JOIN app.build_jobs j ON j.release_id=s.active_release
CROSS JOIN LATERAL jsonb_to_recordset(j.staging->'organizations') AS o(org_id text,name text);
GRANT SELECT ON app.active_organizations TO ctu_api;

CREATE OR REPLACE FUNCTION app.switch_release(release uuid, actor uuid, rollback_requested boolean)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    candidate app.build_jobs;
    previous app.build_settings;
    stamp jsonb;
BEGIN
    SELECT * INTO candidate FROM app.build_jobs WHERE release_id=release;
    IF NOT FOUND OR candidate.state <> (CASE WHEN rollback_requested THEN 'Retired' ELSE 'Approved' END)
       OR NOT app.release_checked(candidate.staging->'verification'->'questions')
       OR NOT EXISTS (SELECT FROM app.users WHERE id=actor AND role='ADMIN' AND NOT locked)
       OR NOT pg_try_advisory_xact_lock(707,hashtext(candidate.target)) THEN
        RETURN NULL;
    END IF;
    SELECT * INTO previous FROM app.build_settings FOR UPDATE;
    IF NOT FOUND OR previous.active_target=candidate.target OR NOT EXISTS (
        SELECT FROM app.graph_targets WHERE target=candidate.target AND job_id=candidate.job_id FOR SHARE
    ) THEN RETURN NULL; END IF;

    stamp := jsonb_build_object('actor',actor,'at',clock_timestamp());
    UPDATE app.build_jobs SET state='Retired',
        staging=jsonb_set(staging,'{history}',coalesce(staging->'history','[]') ||
            (stamp || jsonb_build_object('action','retire'))) ||
            CASE WHEN rollback_requested THEN '{"needs_review":true}'::jsonb ELSE '{}' END
    WHERE release_id=previous.active_release AND state='Active';
    IF previous.active_release IS NOT NULL AND NOT FOUND THEN RETURN NULL; END IF;
    UPDATE app.build_jobs SET state='Active',
        staging=jsonb_set(staging,'{history}',coalesce(staging->'history','[]') ||
            (stamp || jsonb_build_object('action',CASE WHEN rollback_requested THEN 'rollback' ELSE 'activate' END)))
    WHERE job_id=candidate.job_id;
    UPDATE app.build_settings SET active_release=release, active_target=candidate.target;
    RETURN candidate.job_id;
END $$;
REVOKE ALL ON FUNCTION app.switch_release(uuid,uuid,boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.switch_release(uuid,uuid,boolean) TO ctu_api;

-- Keep the shared lock only through admission, never while the model runs.
CREATE OR REPLACE FUNCTION app.hold_pointer() RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT active_release FROM app.build_settings FOR SHARE
$$;
REVOKE ALL ON FUNCTION app.hold_pointer() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.hold_pointer() TO ctu_api;
GRANT SELECT ON app.writable_graphs TO ctu_api;
