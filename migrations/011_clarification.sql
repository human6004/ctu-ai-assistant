CREATE SCHEMA IF NOT EXISTS ai;
GRANT USAGE ON SCHEMA ai TO ctu_api;

ALTER TABLE app.runs DROP CONSTRAINT IF EXISTS runs_execution_check;
ALTER TABLE app.runs ADD CONSTRAINT runs_execution_check
    CHECK (execution IN (
        'running', 'waiting_clarification', 'completed', 'failed', 'cancelled', 'interrupted', 'expired'
    ));

ALTER TABLE app.runs DROP CONSTRAINT IF EXISTS runs_status_check;
ALTER TABLE app.runs ADD CONSTRAINT runs_status_check
    CHECK (status IN ('ANSWERED', 'PARTIAL', 'CLARIFY', 'ABSTAINED', 'UNAVAILABLE'));

ALTER TABLE app.runs
    ADD COLUMN IF NOT EXISTS clarify_event_id text,
    ADD COLUMN IF NOT EXISTS clarify_expires_at timestamptz,
    ADD COLUMN IF NOT EXISTS last_event_id integer NOT NULL DEFAULT 0;

CREATE UNIQUE INDEX IF NOT EXISTS one_waiting_clarification_per_thread
    ON app.runs (conversation_id)
    WHERE execution = 'waiting_clarification';

GRANT UPDATE (clarify_event_id, clarify_expires_at, last_event_id) ON app.runs TO ctu_api;

-- Allow multiple clarification turns in one run while enforcing exact turn ordering and uniqueness.
ALTER TABLE app.messages DROP CONSTRAINT IF EXISTS messages_run_id_role_key;
ALTER TABLE app.messages
    ADD COLUMN IF NOT EXISTS turn_seq integer NOT NULL DEFAULT 1,
    ADD COLUMN IF NOT EXISTS message_kind text NOT NULL DEFAULT 'question'
        CHECK (message_kind IN ('question', 'clarify', 'clarification_reply', 'answer')),
    ADD COLUMN IF NOT EXISTS clarification_id text;

UPDATE app.messages
SET turn_seq = 2, message_kind = 'answer'
WHERE role = 'assistant' AND message_kind = 'question' AND turn_seq = 1;

CREATE UNIQUE INDEX IF NOT EXISTS messages_run_turn_seq
    ON app.messages (run_id, turn_seq);
CREATE UNIQUE INDEX IF NOT EXISTS messages_one_question_per_run
    ON app.messages (run_id) WHERE message_kind = 'question';
CREATE UNIQUE INDEX IF NOT EXISTS messages_one_answer_per_run
    ON app.messages (run_id) WHERE message_kind = 'answer';
CREATE UNIQUE INDEX IF NOT EXISTS messages_one_clarify_per_role
    ON app.messages (run_id, clarification_id, role) WHERE clarification_id IS NOT NULL;

CREATE OR REPLACE TRIGGER protect_reader BEFORE INSERT OR UPDATE OF release_id,execution ON app.runs
    FOR EACH ROW WHEN (NEW.release_id IS NOT NULL AND NEW.execution IN ('running', 'waiting_clarification'))
    EXECUTE FUNCTION app.guard_graph_target();

-- Only a committed expiry releases a pin. A concurrent resume may still be
-- committing when the old deadline passes. Enqueue expires overdue rows first.
CREATE OR REPLACE VIEW app.writable_graphs AS
SELECT t.job_id, t.target, t.database_id
FROM app.graph_targets t CROSS JOIN app.build_settings s
WHERE t.target IS DISTINCT FROM s.active_target
  AND NOT EXISTS (
    SELECT FROM app.runs r JOIN app.build_jobs j USING (release_id)
    WHERE j.target = t.target
      AND (r.execution IN ('running', 'waiting_clarification') OR r.draining)
  );
GRANT SELECT ON app.writable_graphs TO ctu_builder;
GRANT SELECT ON app.writable_graphs TO ctu_api;
