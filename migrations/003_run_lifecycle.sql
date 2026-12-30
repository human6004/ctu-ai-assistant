ALTER TABLE app.conversations
    ADD COLUMN IF NOT EXISTS creation_hash bytea,
    ADD COLUMN IF NOT EXISTS created_at timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS conversation_receipt
    ON app.conversations (user_id, creation_hash);

ALTER TABLE app.runs DROP CONSTRAINT IF EXISTS runs_execution_check;
ALTER TABLE app.runs ADD CONSTRAINT runs_execution_check
    CHECK (execution IN ('running','completed','failed','cancelled','interrupted'));
