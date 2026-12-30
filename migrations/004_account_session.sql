ALTER TABLE app.sessions
    ADD COLUMN IF NOT EXISTS login_session_id uuid NOT NULL UNIQUE DEFAULT gen_random_uuid();

-- Local profile hints only. No mapping to legal organization identifiers.
CREATE TABLE IF NOT EXISTS app.account_units (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 150),
    normalized_name text NOT NULL UNIQUE
);

ALTER TABLE app.users
    ADD COLUMN IF NOT EXISTS locked boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    ADD COLUMN IF NOT EXISTS unit_id uuid REFERENCES app.account_units(id),
    ADD COLUMN IF NOT EXISTS position text CHECK (char_length(position) BETWEEN 1 AND 150),
    ADD COLUMN IF NOT EXISTS form_of_address text NOT NULL DEFAULT 'Anh/Chị'
        CHECK (form_of_address IN ('Anh/Chị', 'Thầy/Cô', 'Trung tính'));

GRANT SELECT, INSERT (name, normalized_name) ON app.account_units TO ctu_api;
GRANT INSERT (email, password_hash, role, unit_id, position),
    UPDATE (role, locked, version, unit_id, position, form_of_address) ON app.users TO ctu_api;
