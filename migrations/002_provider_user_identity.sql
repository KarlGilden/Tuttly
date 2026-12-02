BEGIN;

-- Upgrade databases created with the original session migration.
DO $$
BEGIN
    IF to_regclass('learners') IS NOT NULL AND to_regclass('users') IS NULL THEN
        ALTER TABLE learners RENAME TO users;
        ALTER TABLE users RENAME CONSTRAINT learners_pkey TO users_pkey;
        ALTER TABLE sessions RENAME COLUMN learner_id TO user_id;
        ALTER TABLE sessions RENAME CONSTRAINT sessions_learner_id_fkey TO sessions_user_id_fkey;
        ALTER INDEX sessions_by_learner_activity RENAME TO sessions_by_user_activity;
    END IF;
END;
$$;

ALTER TABLE users ADD COLUMN provider_user_id text UNIQUE;

COMMIT;
