ALTER TABLE app.conversations ADD COLUMN IF NOT EXISTS title bytea;
GRANT UPDATE (title) ON app.conversations TO ctu_api;
