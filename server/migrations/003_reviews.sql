BEGIN;

CREATE TABLE reviews (
    user_id uuid NOT NULL REFERENCES users (id),
    request_id uuid NOT NULL,
    submitted_text text NOT NULL,
    completed boolean NOT NULL DEFAULT false,
    PRIMARY KEY (user_id, request_id)
);

CREATE TABLE corrections (
    user_id uuid NOT NULL,
    request_id uuid NOT NULL,
    position integer NOT NULL CHECK (position >= 0),
    original text NOT NULL CHECK (original <> ''),
    corrected text NOT NULL CHECK (corrected <> '' AND corrected <> original),
    explanation text NOT NULL CHECK (explanation <> ''),
    category text NOT NULL CHECK (category <> ''),
    PRIMARY KEY (user_id, request_id, position),
    FOREIGN KEY (user_id, request_id) REFERENCES reviews (user_id, request_id)
);

CREATE TABLE review_attempts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL,
    request_id uuid NOT NULL,
    attempted_at timestamptz NOT NULL DEFAULT now(),
    outcome text NOT NULL CHECK (outcome IN ('succeeded', 'failed')),
    provider text NOT NULL,
    model text NOT NULL,
    latency_ms double precision NOT NULL,
    input_tokens integer,
    output_tokens integer,
    total_tokens integer,
    FOREIGN KEY (user_id, request_id) REFERENCES reviews (user_id, request_id)
);

COMMIT;
