CREATE INDEX IF NOT EXISTS audit_recent ON app.audit_log (occurred_at DESC, request_id DESC);

GRANT SELECT (request_id, occurred_at, actor, action, target, result)
    ON app.audit_log TO ctu_api;
