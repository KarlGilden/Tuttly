from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from .session_repository import SessionDetail, SessionRepository, SessionSummary


class PostgresSessionRepository(SessionRepository):
    def __init__(self, connection: Connection[DictRow]) -> None:
        self.connection = connection

    def create(self, learner_id: UUID) -> SessionSummary:
        with self.connection.transaction():
            row = self.connection.execute(
                """
                INSERT INTO sessions (learner_id)
                VALUES (%s)
                RETURNING id, language, created_at, last_activity_at
                """,
                (learner_id,),
            ).fetchone()
            return SessionSummary.model_validate(row)

    def list_for_learner(self, learner_id: UUID) -> list[SessionSummary]:
        rows = self.connection.execute(
            """
            SELECT id, language, created_at, last_activity_at
            FROM sessions
            WHERE learner_id = %s
            ORDER BY last_activity_at DESC, created_at DESC, id DESC
            """,
            (learner_id,),
        ).fetchall()
        return [SessionSummary.model_validate(row) for row in rows]

    def find(self, learner_id: UUID, session_id: UUID) -> SessionDetail | None:
        session = self.connection.execute(
            """
            SELECT id, language, created_at, last_activity_at
            FROM sessions
            WHERE id = %s AND learner_id = %s
            """,
            (session_id, learner_id),
        ).fetchone()
        if session is None:
            return None

        transcript = self.connection.execute(
            """
            SELECT id, role, text, created_at
            FROM session_messages
            WHERE session_id = %s
            ORDER BY position
            """,
            (session_id,),
        ).fetchall()
        return SessionDetail.model_validate({**session, "transcript": transcript})
