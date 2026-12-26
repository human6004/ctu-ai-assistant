ALTER TABLE app.runs DROP CONSTRAINT IF EXISTS runs_status_check;
ALTER TABLE app.runs ADD CONSTRAINT runs_status_check
    CHECK (status IN ('ANSWERED', 'PARTIAL', 'ABSTAINED', 'UNAVAILABLE')) NOT VALID;

ALTER TABLE app.runs
    ADD COLUMN IF NOT EXISTS policy_version text,
    ADD COLUMN IF NOT EXISTS policy_action text
        CHECK (policy_action IN ('UNAVAILABLE', 'ABSTAIN', 'CLARIFY', 'RETRIEVE_MORE', 'PARTIAL', 'ANSWER')),
    ADD COLUMN IF NOT EXISTS trace jsonb;

GRANT UPDATE (policy_version, policy_action, trace) ON app.runs TO ctu_api;
