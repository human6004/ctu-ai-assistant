-- Only the encrypted note is additional private content. The signed-in owner
-- reports an immutable turn and its pinned release, never a client-supplied copy.
CREATE TABLE IF NOT EXISTS app.feedback (
    feedback_id uuid PRIMARY KEY,
    run_id uuid NOT NULL REFERENCES app.runs(run_id) ON DELETE CASCADE,
    reason text NOT NULL CHECK (reason IN ('inaccurate','citation','system','other')),
    note bytea NOT NULL,
    status text NOT NULL DEFAULT 'new' CHECK (status IN ('new','processing','resolved')),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX IF NOT EXISTS feedback_run ON app.feedback (run_id);
CREATE INDEX IF NOT EXISTS feedback_recent ON app.feedback (created_at DESC, feedback_id DESC);
GRANT SELECT, INSERT, UPDATE (status, updated_at) ON app.feedback TO ctu_api;

-- Keep unrestricted DELETE off the API role. Replay uses the same ownership guard.
CREATE OR REPLACE FUNCTION app.purge_conversation(owner_id uuid, chat_id uuid)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    PERFORM FROM app.conversations WHERE user_id=owner_id AND conversation_id=chat_id FOR UPDATE;
    IF NOT FOUND THEN RETURN; END IF;
    DELETE FROM ai.checkpoint_writes WHERE thread_id=chat_id::text;
    DELETE FROM ai.checkpoint_blobs WHERE thread_id=chat_id::text;
    DELETE FROM ai.checkpoints WHERE thread_id=chat_id::text;
    DELETE FROM app.messages m USING app.runs r
        WHERE m.run_id=r.run_id AND r.conversation_id=chat_id;
    DELETE FROM app.runs WHERE conversation_id=chat_id;
    DELETE FROM app.conversations WHERE conversation_id=chat_id AND user_id=owner_id;
END $$;
REVOKE ALL ON FUNCTION app.purge_conversation(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.purge_conversation(uuid,uuid) TO ctu_api;
