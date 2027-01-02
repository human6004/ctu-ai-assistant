-- Editorial metadata is append-only. Only approved revisions enter a snapshot.
CREATE TABLE IF NOT EXISTS app.organizations (
    code text NOT NULL,
    version integer NOT NULL,
    data jsonb NOT NULL,
    author uuid NOT NULL REFERENCES app.users,
    saved timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (code,version)
);
CREATE TABLE IF NOT EXISTS app.dossiers (
    id uuid NOT NULL,
    version integer NOT NULL,
    external text,
    data jsonb NOT NULL,
    author uuid NOT NULL REFERENCES app.users,
    saved timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (id,version)
);
CREATE UNIQUE INDEX IF NOT EXISTS dossier_external ON app.dossiers(external) WHERE version=1;
CREATE OR REPLACE VIEW app.directory AS
    SELECT DISTINCT ON (code) * FROM app.organizations ORDER BY code,version DESC;
CREATE OR REPLACE VIEW app.catalog AS
    SELECT DISTINCT ON (id) * FROM app.dossiers ORDER BY id,version DESC;
GRANT SELECT, INSERT ON app.organizations, app.dossiers TO ctu_api;
GRANT SELECT ON app.directory, app.catalog TO ctu_api;

-- Only the draft-specific function can remove editorial originals.
CREATE OR REPLACE FUNCTION app.discard_draft(doc uuid)
RETURNS SETOF text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE originals uuid[];
BEGIN
    PERFORM pg_advisory_xact_lock(709);
    IF EXISTS (SELECT FROM app.snapshot_revisions s JOIN app.revisions r ON r.id=s.revision
               WHERE r.document_id=doc) THEN
        RAISE EXCEPTION 'Snapshot source';
    END IF;
    SELECT array_agg(coalesce(source_id,document_id)) INTO originals FROM app.revisions WHERE document_id=doc;
    RETURN QUERY SELECT record->>'source_hash' FROM app.approvals WHERE revision IN (SELECT id FROM app.revisions WHERE document_id=doc);
    DELETE FROM app.approvals WHERE revision IN (SELECT id FROM app.revisions WHERE document_id=doc);
    DELETE FROM app.revisions WHERE document_id=doc;
    DELETE FROM app.dossiers WHERE id=doc;
    RETURN QUERY DELETE FROM app.imports WHERE coalesce(dossier,id)=doc RETURNING digest;
    RETURN QUERY DELETE FROM app.documents WHERE id=ANY(originals) RETURNING pdf_hash;
END $$;
REVOKE ALL ON FUNCTION app.discard_draft FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.discard_draft TO ctu_api;
GRANT DELETE ON app.imports, app.organizations TO ctu_api;
