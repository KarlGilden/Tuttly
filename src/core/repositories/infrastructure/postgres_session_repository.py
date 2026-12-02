from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from ..session_repository import SessionDetail, SessionRepository, SessionSummary


class PostgresSessionRepository(SessionRepository):
    def __init__(self, connection: Connection[DictRow]) -> None:
        self.connection = connection

    def create(self, user_id: UUID) -> SessionSummary:
        with self.connection.transaction():
            row = self.connection.execute(
                """
                INSERT INTO sessions (user_id)
                VALUES (%s)
                RETURNING id, language, created_at, last_activity_at
                """,
                (user_id,),
            ).fetchone()
            return SessionSummary.model_validate(row)

    def list_for_user(self, user_id: UUID) -> list[SessionSummary]:
        rows = self.connection.execute(
            """
            SELECT id, language, created_at, last_activity_at
            FROM sessions
            WHERE user_id = %s
            ORDER BY last_activity_at DESC, created_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
        return [SessionSummary.model_validate(row) for row in rows]

    def find(self, user_id: UUID, session_id: UUID) -> SessionDetail | None:
        session = self.connection.execute(
            """
            SELECT id, language, created_at, last_activity_at
            FROM sessions
            WHERE id = %s AND user_id = %s
            """,
            (session_id, user_id),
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
