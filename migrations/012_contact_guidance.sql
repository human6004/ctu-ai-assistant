-- Operational data only. A contact or topic never grants legal responsibility.
CREATE TABLE IF NOT EXISTS app.topic_contacts (
    release_id uuid NOT NULL REFERENCES app.build_jobs(release_id),
    topic text NOT NULL CHECK (btrim(topic) <> ''),
    org_id text NOT NULL,
    PRIMARY KEY (release_id, topic)
);

CREATE TABLE IF NOT EXISTS app.organization_contacts (
    release_id uuid NOT NULL REFERENCES app.build_jobs(release_id),
    org_id text NOT NULL,
    field text NOT NULL CHECK (field IN ('phone', 'email', 'address')),
    value text NOT NULL,
    source_ref text,
    PRIMARY KEY (release_id, org_id, field)
);

GRANT SELECT ON app.topic_contacts, app.organization_contacts TO ctu_api;
