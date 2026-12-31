CREATE TABLE IF NOT EXISTS app.model_settings (
    scope text PRIMARY KEY CHECK (scope IN ('chat','document','embedding','ocr')),
    revision integer NOT NULL DEFAULT 1,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    sealed bytea NOT NULL
);
GRANT SELECT, INSERT, UPDATE ON app.model_settings TO ctu_api;
GRANT UPDATE (embedding) ON app.build_settings TO ctu_api;
CREATE OR REPLACE VIEW app.worker_models AS
    SELECT scope, sealed FROM app.model_settings WHERE scope <> 'chat';
GRANT SELECT ON app.worker_models TO ctu_builder;
