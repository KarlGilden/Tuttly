from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from ...models.analytics.token_usage import GenerationMetadata
from ...models.chat.turn import ChatTurn, ReviewOutcome, TranscriptMessage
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
            SELECT message.id, message.role, message.text, message.created_at,
                   CASE WHEN message.review_status IS NOT NULL THEN jsonb_build_object(
                       'status', message.review_status,
                       'error', CASE WHEN message.review_status = 'failed'
                                     THEN 'review_generation_failed' END,
                       'corrections', COALESCE(feedback.corrections, '[]'::jsonb)
                   ) END AS review
            FROM session_messages AS message
            LEFT JOIN LATERAL (
                SELECT jsonb_agg(jsonb_build_object(
                    'original', original, 'corrected', corrected,
                    'explanation', explanation, 'category', category
                ) ORDER BY position) AS corrections
                FROM corrections
                WHERE source_message_id = message.id AND user_id = %s
            ) AS feedback ON message.review_status = 'succeeded'
            WHERE message.session_id = %s
            ORDER BY message.position
            """,
            (user_id, session_id),
        ).fetchall()
        return SessionDetail.model_validate({**session, "transcript": transcript})

    def save_turn(
        self,
        user_id: UUID,
        session_id: UUID,
        text: str,
        reply: str | None,
        review: ReviewOutcome,
        reply_metadata: GenerationMetadata,
        review_metadata: GenerationMetadata,
    ) -> ChatTurn | None:
        with self.connection.transaction():
            session = self.connection.execute(
                "SELECT id FROM sessions WHERE id = %s AND user_id = %s FOR UPDATE",
                (session_id, user_id),
            ).fetchone()
            if session is None:
                return None

            turn = None
            if reply is not None:
                turn = self._append_turn(user_id, session_id, text, reply, review)

            user_message_id = turn.user_message.id if turn else None
            with self.connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO chat_generation_attempts (
                        session_id, user_message_id, task, outcome, provider, model,
                        latency_ms, input_tokens, output_tokens, total_tokens
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    [
                        (session_id, user_message_id, task, outcome, metadata.provider,
                         metadata.model, metadata.latency_ms, metadata.input_tokens,
                         metadata.output_tokens, metadata.total_tokens)
                        for task, outcome, metadata in (
                            ("reply", "failed" if reply is None else "succeeded", reply_metadata),
                            ("review", review.status, review_metadata),
                        )
                    ],
                )
            return turn

    def _append_turn(
        self, user_id: UUID, session_id: UUID, text: str, reply: str, review: ReviewOutcome
    ) -> ChatTurn:
        position = self.connection.execute(
            "SELECT COALESCE(MAX(position) + 1, 0) AS next FROM session_messages WHERE session_id = %s",
            (session_id,),
        ).fetchone()["next"]
        rows = self.connection.execute(
            """
            INSERT INTO session_messages (session_id, position, role, text, review_status)
            VALUES (%s, %s, 'user', %s, %s), (%s, %s, 'assistant', %s, NULL)
            RETURNING id, role, text, created_at
            """,
            (session_id, position, text, review.status, session_id, position + 1, reply),
        ).fetchall()
        messages = {row["role"]: row for row in rows}
        user_message = TranscriptMessage.model_validate({**messages["user"], "review": review})
        with self.connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO corrections
                    (user_id, source_message_id, position, original, corrected, explanation, category)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (user_id, user_message.id, index, correction.original, correction.corrected,
                     correction.explanation, correction.category.value)
                    for index, correction in enumerate(review.corrections)
                ],
            )
        self.connection.execute(
            "UPDATE sessions SET last_activity_at = clock_timestamp() WHERE id = %s",
            (session_id,),
        )
        return ChatTurn(
            user_message=user_message,
            assistant_message=TranscriptMessage.model_validate(messages["assistant"]),
        )
