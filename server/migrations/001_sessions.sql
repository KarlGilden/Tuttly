BEGIN;

CREATE TABLE users (
    id uuid PRIMARY KEY
);

INSERT INTO users (id) VALUES ('00000000-0000-0000-0000-000000000001');

CREATE TABLE sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users (id),
    language text NOT NULL DEFAULT 'de' CHECK (language = 'de'),
    created_at timestamptz NOT NULL DEFAULT now(),
    last_activity_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX sessions_by_user_activity
    ON sessions (user_id, last_activity_at DESC, created_at DESC, id DESC);

CREATE TABLE session_messages (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    position integer NOT NULL CHECK (position >= 0),
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    text text NOT NULL CHECK (text <> ''),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (session_id, position)
);

COMMIT;
