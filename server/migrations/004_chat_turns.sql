BEGIN;

ALTER TABLE session_messages ADD COLUMN review_status text
    CHECK (review_status IS NULL OR (role = 'user' AND review_status IN ('succeeded', 'failed')));

ALTER TABLE corrections
    DROP CONSTRAINT corrections_pkey,
    ALTER COLUMN request_id DROP NOT NULL,
    ADD COLUMN id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    ADD COLUMN source_message_id uuid REFERENCES session_messages (id) ON DELETE SET NULL,
    ADD CONSTRAINT corrections_one_source CHECK (request_id IS NULL OR source_message_id IS NULL),
    ADD UNIQUE (user_id, request_id, position),
    ADD UNIQUE (source_message_id, position);

CREATE TABLE chat_generation_attempts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    user_message_id uuid REFERENCES session_messages (id) ON DELETE SET NULL,
    task text NOT NULL CHECK (task IN ('reply', 'review')),
    outcome text NOT NULL CHECK (outcome IN ('succeeded', 'failed')),
    attempted_at timestamptz NOT NULL DEFAULT now(),
    provider text NOT NULL,
    model text NOT NULL,
    latency_ms double precision NOT NULL,
    input_tokens integer,
    output_tokens integer,
    total_tokens integer
);

COMMIT;
