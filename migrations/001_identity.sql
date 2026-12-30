CREATE SCHEMA IF NOT EXISTS app;

CREATE TABLE IF NOT EXISTS app.users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text NOT NULL UNIQUE CHECK (email = lower(email)),
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('ADMIN', 'LEGAL_OFFICER', 'USER')),
    terms_accepted_at timestamptz
);

CREATE TABLE IF NOT EXISTS app.sessions (
    access_hash bytea PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES app.users(id),
    access_expires_at timestamptz NOT NULL,
    refresh_hash bytea NOT NULL UNIQUE,
    refresh_expires_at timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS sessions_user_idx ON app.sessions (user_id);

CREATE TABLE IF NOT EXISTS app.rate_limits (
    bucket bytea PRIMARY KEY,
    attempts integer NOT NULL,
    expires_at timestamptz NOT NULL
);
GRANT SELECT, INSERT, UPDATE, DELETE ON app.rate_limits TO ctu_api;

CREATE TABLE IF NOT EXISTS app.audit_log (
    request_id uuid PRIMARY KEY,
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    actor text NOT NULL,
    action text NOT NULL,
    target text NOT NULL,
    result text NOT NULL CHECK (result IN ('success', 'failure'))
);
GRANT INSERT ON app.audit_log TO ctu_api;

GRANT USAGE ON SCHEMA app TO ctu_api;
GRANT SELECT ON app.users TO ctu_api;
GRANT UPDATE (terms_accepted_at, password_hash) ON app.users TO ctu_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON app.sessions TO ctu_api;
