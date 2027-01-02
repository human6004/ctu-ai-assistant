ALTER TABLE app.documents ADD COLUMN IF NOT EXISTS method text NOT NULL DEFAULT 'pdf';
CREATE TABLE IF NOT EXISTS app.imports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    digest text NOT NULL UNIQUE,
    name text NOT NULL,
    author uuid NOT NULL REFERENCES app.users,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','reading','suggesting','failed','ready')),
    note text,
    supplied jsonb
);
GRANT SELECT, INSERT, UPDATE(state,note,supplied,name,author,digest) ON app.imports TO ctu_api;
GRANT SELECT, UPDATE(state,note,supplied) ON app.imports TO ctu_builder;
ALTER TABLE app.revisions ADD COLUMN IF NOT EXISTS layout jsonb;
-- document_id is the stable dossier, source_id pins the physical original for each revision.
ALTER TABLE app.imports ADD COLUMN IF NOT EXISTS dossier uuid;
ALTER TABLE app.revisions ADD COLUMN IF NOT EXISTS source_id uuid REFERENCES app.documents;
CREATE UNIQUE INDEX IF NOT EXISTS one_pending_original ON app.imports(dossier)
    WHERE state IN ('queued','reading','suggesting');
ALTER TABLE app.imports ADD COLUMN IF NOT EXISTS attempt uuid;
GRANT UPDATE(attempt) ON app.imports TO ctu_builder;
-- A queued import can only append a draft to its own, unchanged document.
DROP FUNCTION IF EXISTS app.finish_import(uuid,jsonb,jsonb,text,text);
CREATE OR REPLACE FUNCTION app.finish_import(job uuid, regions jsonb, draft jsonb, method text, warning text, positions jsonb)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE item app.imports; prior app.revisions; dossier_id uuid;
BEGIN
    PERFORM pg_advisory_xact_lock(709);
    SELECT * INTO STRICT item FROM app.imports WHERE id=job AND state IN ('reading','suggesting') FOR UPDATE;
    dossier_id := coalesce(item.dossier,job);
    SELECT * INTO prior FROM app.revisions WHERE document_id=dossier_id ORDER BY sequence DESC LIMIT 1;
    IF item.supplied ? 'revision' THEN
        IF prior.id IS DISTINCT FROM (item.supplied->>'revision')::uuid THEN RAISE EXCEPTION 'Stale draft'; END IF;
    ELSE
        INSERT INTO app.documents(id,pdf_hash,boxes,method) VALUES(job,item.digest,regions,method);
    END IF;
    IF prior.id IS NULL AND job<>dossier_id THEN
        RAISE EXCEPTION 'Missing dossier original';
    END IF;
    INSERT INTO app.revisions(document_id,sequence,author,content,layout,source_id)
        VALUES(dossier_id,coalesce(prior.sequence,0)+1,item.author,draft,positions,job);
    UPDATE app.imports SET state='ready',note=warning,supplied=NULL WHERE id=job;
END $$;
REVOKE ALL ON FUNCTION app.finish_import FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.finish_import TO ctu_builder;
CREATE OR REPLACE VIEW app.import_targets AS
    SELECT DISTINCT ON (r.document_id) r.document_id, a.record->>'number' AS number,
        a.record->'units' AS units, a.record->>'kind' AS kind,a.record->>'issuer' AS issuer,
        a.record->>'issued' AS issued,a.record->>'title' AS title
    FROM app.approvals a JOIN app.revisions r ON r.id=a.revision
    ORDER BY r.document_id,r.sequence DESC;
GRANT SELECT ON app.import_targets TO ctu_builder,ctu_api;
