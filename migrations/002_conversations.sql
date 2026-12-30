CREATE TABLE IF NOT EXISTS app.conversations (
    conversation_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES app.users(id),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX IF NOT EXISTS conversations_by_owner
ON app.conversations (user_id, updated_at DESC, conversation_id);

GRANT SELECT, INSERT, UPDATE (updated_at) ON app.conversations TO ctu_api;

CREATE TABLE IF NOT EXISTS app.runs (
    run_id uuid PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES app.conversations(conversation_id),
    request_id uuid NOT NULL UNIQUE,
    key_hash bytea NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    as_of date NOT NULL,
    release_id uuid,
    execution text NOT NULL DEFAULT 'running' CHECK (execution IN ('running','completed','failed')),
    status text CHECK (status IN ('ANSWERED','ABSTAINED','UNAVAILABLE')),
    abstain_reason text,
    model_profile text,
    first_progress_ms double precision,
    first_content_ms double precision,
    duration_ms double precision,
    UNIQUE (conversation_id, key_hash)
);

CREATE TABLE IF NOT EXISTS app.messages (
    message_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id uuid NOT NULL REFERENCES app.runs(run_id),
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    content bytea NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (run_id, role)
);

GRANT SELECT, INSERT ON app.messages, app.runs TO ctu_api;
GRANT UPDATE (execution, status, abstain_reason, model_profile, first_progress_ms, first_content_ms,
              duration_ms) ON app.runs TO ctu_api;
