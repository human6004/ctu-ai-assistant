ALTER TABLE app.users
    ADD COLUMN IF NOT EXISTS full_name text CHECK (char_length(full_name) BETWEEN 1 AND 150);
GRANT INSERT (full_name), UPDATE (full_name) ON app.users TO ctu_api;

-- Background work checks the original channel after the HTTP request has ended.
ALTER TABLE app.sessions
    ADD COLUMN IF NOT EXISTS mobile boolean NOT NULL DEFAULT false;
