ALTER TABLE incidents ADD COLUMN severity text NOT NULL DEFAULT 'medium';
ALTER TABLE users ADD COLUMN workspace_name text NOT NULL DEFAULT 'Personal workspace';
CREATE TABLE analyst_notes(id bigserial PRIMARY KEY,incident bigint NOT NULL REFERENCES incidents ON DELETE CASCADE,
 author uuid NOT NULL REFERENCES users ON DELETE CASCADE, body text NOT NULL, created timestamptz NOT NULL DEFAULT now());
CREATE INDEX notes_by_incident ON analyst_notes(incident,id);
CREATE TABLE watermarks(app uuid PRIMARY KEY REFERENCES applications ON DELETE CASCADE, last_bucket double precision NOT NULL);
