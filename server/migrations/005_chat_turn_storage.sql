BEGIN;

CREATE TABLE chat_turns (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    user_message text NOT NULL CHECK (user_message ~ '[^[:space:]]'),
    response text CHECK (response ~ '[^[:space:]]'),
    created_at timestamptz NOT NULL DEFAULT now(),
    response_created_at timestamptz,
    CHECK ((response IS NULL) = (response_created_at IS NULL))
);

CREATE INDEX chat_turns_by_session_created_at
    ON chat_turns (session_id, created_at, id);

CREATE FUNCTION prevent_chat_turn_user_message_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'A Turn user_message is immutable' USING ERRCODE = 'check_violation';
END;
$$;

CREATE TRIGGER chat_turn_user_message_immutable
    BEFORE UPDATE ON chat_turns
    FOR EACH ROW
    WHEN (OLD.user_message IS DISTINCT FROM NEW.user_message)
    EXECUTE FUNCTION prevent_chat_turn_user_message_update();

COMMIT;
