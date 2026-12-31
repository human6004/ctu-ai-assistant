CREATE TABLE IF NOT EXISTS app.documents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    pdf_hash text NOT NULL UNIQUE,
    boxes jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS app.revisions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES app.documents,
    sequence integer NOT NULL,
    content jsonb NOT NULL,
    author uuid NOT NULL REFERENCES app.users,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    UNIQUE (document_id,sequence)
);
CREATE TABLE IF NOT EXISTS app.approvals (
    revision uuid PRIMARY KEY REFERENCES app.revisions,
    reviewer uuid NOT NULL REFERENCES app.users,
    reviewed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    record jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS app.snapshot_revisions (
    snapshot_id uuid NOT NULL REFERENCES app.data_snapshots,
    revision uuid NOT NULL REFERENCES app.approvals,
    PRIMARY KEY (snapshot_id,revision)
);
GRANT SELECT, INSERT ON app.documents, app.revisions, app.approvals, app.snapshot_revisions TO ctu_api;
GRANT INSERT ON app.data_snapshots TO ctu_api;
GRANT SELECT (snapshot_id,created_at,version) ON app.build_jobs TO ctu_api;
