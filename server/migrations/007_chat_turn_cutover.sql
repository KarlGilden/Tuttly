BEGIN;

ALTER TABLE sessions RENAME COLUMN language TO target_language;
DROP INDEX sessions_by_user_activity;

ALTER TABLE chat_generation_attempts
    DROP CONSTRAINT chat_generation_attempts_user_message_id_fkey;
UPDATE chat_generation_attempts SET user_message_id = NULL WHERE user_message_id IS NOT NULL;
ALTER TABLE chat_generation_attempts RENAME COLUMN user_message_id TO turn_id;
ALTER TABLE chat_generation_attempts
    ADD FOREIGN KEY (turn_id) REFERENCES chat_turns (id) ON DELETE SET NULL;

ALTER TABLE corrections DROP COLUMN source_message_id;
DROP TABLE session_messages;

DELETE FROM corrections WHERE
    original !~ '[^[:space:]]' OR corrected !~ '[^[:space:]]'
    OR explanation !~ '[^[:space:]]' OR category NOT IN (
        'grammar:word_order', 'grammar:case', 'grammar:gender', 'grammar:agreement',
        'grammar:conjugation', 'grammar:tense', 'grammar:article', 'grammar:preposition',
        'grammar:other', 'word_choice', 'spelling', 'uncertain'
    );
ALTER TABLE corrections VALIDATE CONSTRAINT corrections_nonblank;
ALTER TABLE corrections VALIDATE CONSTRAINT corrections_category;

CREATE OR REPLACE FUNCTION validate_chat_turn_correction()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM 1
    FROM chat_turns AS turn
    JOIN sessions AS session ON session.id = turn.session_id
    JOIN corrections AS correction ON correction.id = NEW.correction_id
    WHERE turn.id = NEW.turn_id
      AND session.user_id = correction.user_id
      AND session.target_language = correction.target_language
      AND correction.request_id IS NULL
      AND strpos(turn.user_message, correction.original) > 0
    FOR SHARE OF turn, session, correction;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Invalid source Turn for Correction' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

COMMIT;
