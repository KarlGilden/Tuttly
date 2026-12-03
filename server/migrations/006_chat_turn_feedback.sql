BEGIN;

ALTER TABLE sessions
    ADD COLUMN title text CHECK (title ~ '[^[:space:]]');

CREATE INDEX sessions_by_owner_language_activity
    ON sessions (user_id, language, last_activity_at DESC, created_at DESC, id DESC);

ALTER TABLE corrections
    ADD COLUMN target_language text NOT NULL DEFAULT 'de' CHECK (target_language = 'de'),
    ADD COLUMN created_at timestamptz NOT NULL DEFAULT now(),
    ADD CONSTRAINT corrections_user_fk FOREIGN KEY (user_id) REFERENCES users (id),
    ADD CONSTRAINT corrections_nonblank CHECK (
        original ~ '[^[:space:]]' AND corrected ~ '[^[:space:]]'
        AND explanation ~ '[^[:space:]]'
    ) NOT VALID,
    ADD CONSTRAINT corrections_category CHECK (category IN (
        'grammar:word_order', 'grammar:case', 'grammar:gender', 'grammar:agreement',
        'grammar:conjugation', 'grammar:tense', 'grammar:article', 'grammar:preposition',
        'grammar:other', 'word_choice', 'spelling', 'uncertain'
    )) NOT VALID;

CREATE INDEX corrections_by_owner_language_created_at
    ON corrections (user_id, target_language, created_at, id);

CREATE TABLE chat_turn_outcomes (
    turn_id uuid NOT NULL REFERENCES chat_turns (id) ON DELETE CASCADE,
    component text NOT NULL CHECK (component IN ('reply', 'review')),
    status text NOT NULL CHECK (status IN ('pending', 'succeeded', 'failed')),
    attempt_id uuid NOT NULL DEFAULT gen_random_uuid(),
    PRIMARY KEY (turn_id, component)
);

CREATE TABLE chat_turn_corrections (
    turn_id uuid NOT NULL REFERENCES chat_turns (id) ON DELETE CASCADE,
    correction_id uuid NOT NULL UNIQUE REFERENCES corrections (id) ON DELETE CASCADE,
    PRIMARY KEY (turn_id, correction_id)
);

CREATE FUNCTION validate_chat_turn_correction()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM 1
    FROM chat_turns AS turn
    JOIN sessions AS session ON session.id = turn.session_id
    JOIN corrections AS correction ON correction.id = NEW.correction_id
    WHERE turn.id = NEW.turn_id
      AND session.user_id = correction.user_id
      AND session.language = correction.target_language
      AND correction.request_id IS NULL
      AND correction.source_message_id IS NULL
      AND strpos(turn.user_message, correction.original) > 0
    FOR SHARE OF turn, session, correction;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Invalid source Turn for Correction' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER chat_turn_correction_source_valid
    BEFORE INSERT OR UPDATE ON chat_turn_corrections
    FOR EACH ROW EXECUTE FUNCTION validate_chat_turn_correction();

COMMIT;
