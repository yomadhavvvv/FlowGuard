CREATE TABLE users (
 id uuid PRIMARY KEY, email text UNIQUE, password text, guest boolean NOT NULL DEFAULT false, created timestamptz DEFAULT now()
);
CREATE TABLE sessions (digest text PRIMARY KEY, owner uuid NOT NULL REFERENCES users ON DELETE CASCADE, expires timestamptz NOT NULL);
CREATE TABLE applications (id uuid PRIMARY KEY, owner uuid REFERENCES users ON DELETE CASCADE, name text NOT NULL,
 mode text NOT NULL CHECK(mode IN ('connected','demo','replay')), created timestamptz NOT NULL DEFAULT now());
CREATE INDEX applications_owner ON applications(owner);
CREATE TABLE keys (id uuid PRIMARY KEY, app uuid NOT NULL REFERENCES applications ON DELETE CASCADE, digest text UNIQUE NOT NULL, prefix text NOT NULL, created timestamptz DEFAULT now());
CREATE TABLE telemetry (app uuid NOT NULL REFERENCES applications ON DELETE CASCADE, kind text NOT NULL, eid text NOT NULL,
 ts double precision NOT NULL, service text NOT NULL, body jsonb NOT NULL, processed boolean DEFAULT false,
 PRIMARY KEY(app,kind,eid));
CREATE INDEX telemetry_lookup ON telemetry(app,kind,ts DESC);
CREATE INDEX telemetry_trace ON telemetry(app,(body->>'trace_id')) WHERE kind='traces';
CREATE INDEX telemetry_pending ON telemetry(app,ts) WHERE kind='traces' AND NOT processed;
CREATE TABLE windows (id bigserial PRIMARY KEY, app uuid NOT NULL REFERENCES applications ON DELETE CASCADE, ts double precision NOT NULL, summary jsonb NOT NULL);
CREATE INDEX windows_recent ON windows(app,ts DESC);
CREATE TABLE incidents (id bigserial PRIMARY KEY, app uuid NOT NULL REFERENCES applications ON DELETE CASCADE,
 opened double precision NOT NULL, last_seen double precision NOT NULL, state text NOT NULL, root text NOT NULL,
 category text NOT NULL, candidates jsonb NOT NULL, timeline jsonb NOT NULL, healthy_streak integer NOT NULL DEFAULT 0);
CREATE INDEX incidents_recent ON incidents(app,last_seen DESC);
CREATE TABLE runs (id uuid PRIMARY KEY, app uuid NOT NULL REFERENCES applications ON DELETE CASCADE, scenario text NOT NULL,
 target text NOT NULL, intensity integer NOT NULL, started double precision NOT NULL, expires double precision NOT NULL,
 state text NOT NULL CHECK(state IN ('running','stopped','expired','reset')));
CREATE UNIQUE INDEX runs_one_active ON runs(state) WHERE state='running';
CREATE INDEX runs_app ON runs(app,started DESC);
