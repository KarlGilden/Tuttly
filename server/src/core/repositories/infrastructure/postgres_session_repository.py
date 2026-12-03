from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from ...models.chat.turn import ChatTurn, ReplyOutcome, ReviewOutcome, TranscriptMessage
from ...models.review.correction import Correction
from ..session_repository import (
    Component, Generation, RetryUnavailable, SessionDetail, SessionRepository,
    SessionSummary, TurnWork, TurnWriteConflict,
)


TURN_DETAILS = """
    SELECT turn.*,
           reply.status AS reply_status, review.status AS review_status,
           feedback.corrections
    FROM chat_turns AS turn
    LEFT JOIN chat_turn_outcomes AS reply ON reply.turn_id = turn.id AND reply.component = 'reply'
    LEFT JOIN chat_turn_outcomes AS review ON review.turn_id = turn.id AND review.component = 'review'
    LEFT JOIN LATERAL (
        SELECT COALESCE(jsonb_agg(jsonb_build_object(
            'id', correction.id, 'original', correction.original, 'corrected', correction.corrected,
            'explanation', correction.explanation, 'category', correction.category
        ) ORDER BY correction.position, correction.id), '[]'::jsonb) AS corrections
        FROM chat_turn_corrections AS link
        JOIN corrections AS correction ON correction.id = link.correction_id
        WHERE link.turn_id = turn.id
    ) AS feedback ON review.status = 'succeeded'
"""


def user_message(row: DictRow) -> TranscriptMessage:
    return TranscriptMessage(
        id=row["id"], role="user", text=row["user_message"], created_at=row["created_at"],
    )


def project_turn(row: DictRow) -> ChatTurn:
    reply = None
    if row["response"] is not None:
        reply = ReplyOutcome(status="succeeded", message=TranscriptMessage(
            id=row["id"], role="assistant", text=row["response"], created_at=row["response_created_at"],
        ))
    elif row["reply_status"] == "failed":
        reply = ReplyOutcome(status="failed", error="reply_generation_failed")

    review = None
    if row["review_status"] == "succeeded":
        review = ReviewOutcome(status="succeeded")
    elif row["review_status"] == "failed":
        review = ReviewOutcome(status="failed", error="review_generation_failed")

    return ChatTurn(
        user_message=user_message(row), reply=reply, review=review, corrections=row["corrections"],
    )


class PostgresSessionRepository(SessionRepository):
    def __init__(self, connection: Connection[DictRow]) -> None:
        self.connection = connection

    def create(self, user_id: UUID) -> SessionSummary:
        with self.connection.transaction():
            row = self.connection.execute(
                """
                INSERT INTO sessions (user_id)
                VALUES (%s)
                RETURNING id, target_language AS language, created_at, last_activity_at
                """,
                (user_id,),
            ).fetchone()
            return SessionSummary.model_validate(row)

    def list_for_user(self, user_id: UUID) -> list[SessionSummary]:
        rows = self.connection.execute(
            """
            SELECT id, target_language AS language, created_at, last_activity_at
            FROM sessions
            WHERE user_id = %s AND target_language = 'de'
            ORDER BY last_activity_at DESC, created_at DESC, id DESC
            """,
            (user_id,),
        ).fetchall()
        return [SessionSummary.model_validate(row) for row in rows]

    def find(self, user_id: UUID, session_id: UUID) -> SessionDetail | None:
        session = self.connection.execute(
            """
            SELECT id, target_language AS language, created_at, last_activity_at
            FROM sessions
            WHERE id = %s AND user_id = %s
            """,
            (session_id, user_id),
        ).fetchone()
        if session is None:
            return None

        rows = self.connection.execute(
            TURN_DETAILS + " WHERE turn.session_id = %s ORDER BY turn.created_at, turn.id",
            (session_id,),
        ).fetchall()
        turns = [project_turn(row) for row in rows]
        transcript = []
        for turn in turns:
            transcript.append(turn.user_message)
            if turn.reply and turn.reply.message:
                transcript.append(turn.reply.message)
        return SessionDetail(**session, transcript=transcript, turns=turns)

    def start_turn(self, user_id: UUID, session_id: UUID, text: str) -> TurnWork | None:
        with self.connection.transaction():
            session = self.connection.execute(
                """
                UPDATE sessions SET last_activity_at = clock_timestamp()
                WHERE id = %s AND user_id = %s RETURNING last_activity_at
                """,
                (session_id, user_id),
            ).fetchone()
            if session is None:
                return None
            turn = self.connection.execute(
                """
                INSERT INTO chat_turns (session_id, user_message, created_at)
                VALUES (%s, %s, %s) RETURNING *
                """,
                (session_id, text, session["last_activity_at"]),
            ).fetchone()
            attempts = self.connection.execute(
                """
                INSERT INTO chat_turn_outcomes (turn_id, component, status)
                VALUES (%s, 'reply', 'pending'), (%s, 'review', 'pending')
                RETURNING component, attempt_id
                """,
                (turn["id"], turn["id"]),
            ).fetchall()
            return TurnWork(
                user_message(turn),
                {row["component"]: row["attempt_id"] for row in attempts},
                self._history(turn),
            )

    def retry_turn(self, user_id: UUID, turn_id: UUID, component: Component) -> TurnWork | None:
        with self.connection.transaction():
            turn = self.connection.execute(
                """
                SELECT turn.* FROM chat_turns AS turn
                JOIN sessions AS session ON session.id = turn.session_id
                WHERE turn.id = %s AND session.user_id = %s
                """,
                (turn_id, user_id),
            ).fetchone()
            if turn is None:
                return None
            attempt = self.connection.execute(
                """
                UPDATE chat_turn_outcomes
                SET status = 'pending', attempt_id = gen_random_uuid()
                WHERE turn_id = %s AND component = %s AND status = 'failed'
                RETURNING attempt_id
                """,
                (turn_id, component),
            ).fetchone()
            if attempt is None:
                raise RetryUnavailable
            history = self._history(turn) if component == "reply" else []
            return TurnWork(user_message(turn), {component: attempt["attempt_id"]}, history)

    def _history(self, turn: DictRow) -> list[tuple[str, str]]:
        rows = self.connection.execute(
            """
            SELECT user_message, CASE WHEN response_created_at <= %s THEN response END AS response
            FROM chat_turns
            WHERE session_id = %s AND (created_at, id) < (%s, %s)
            ORDER BY created_at, id
            """,
            (turn["created_at"], turn["session_id"], turn["created_at"], turn["id"]),
        ).fetchall()
        history = []
        for row in rows:
            history.append(("user", row["user_message"]))
            if row["response"] is not None:
                history.append(("assistant", row["response"]))
        return history

    def finish_turn(self, work: TurnWork, results: dict[Component, Generation]) -> ChatTurn:
        turn_id = work.message.id
        with self.connection.transaction():
            for component, result in results.items():
                status = "failed" if result.output is None else "succeeded"
                updated = self.connection.execute(
                    """
                    UPDATE chat_turn_outcomes SET status = %s
                    WHERE turn_id = %s AND component = %s AND attempt_id = %s AND status = 'pending'
                    """,
                    (status, turn_id, component, work.attempts[component]),
                )
                if updated.rowcount != 1:
                    raise TurnWriteConflict
                if component == "reply" and isinstance(result.output, str):
                    self.connection.execute(
                        """
                        UPDATE chat_turns SET response = %s, response_created_at = clock_timestamp()
                        WHERE id = %s
                        """,
                        (result.output, turn_id),
                    )
                if component == "review" and isinstance(result.output, list):
                    self._save_corrections(turn_id, result.output)
                metadata = result.metadata
                if metadata is None:
                    continue
                self.connection.execute(
                    """
                    INSERT INTO chat_generation_attempts (
                        session_id, turn_id, task, outcome, provider, model,
                        latency_ms, input_tokens, output_tokens, total_tokens
                    )
                    SELECT session_id, id, %s, %s, %s, %s, %s, %s, %s, %s
                    FROM chat_turns WHERE id = %s
                    """,
                    (component, status, metadata.provider, metadata.model, metadata.latency_ms,
                     metadata.input_tokens, metadata.output_tokens, metadata.total_tokens, turn_id),
                )
            row = self.connection.execute(TURN_DETAILS + " WHERE turn.id = %s", (turn_id,)).fetchone()
            return project_turn(row)

    def _save_corrections(self, turn_id: UUID, corrections: list[Correction]) -> None:
        for position, correction in enumerate(corrections):
            self.connection.execute(
                """
                WITH saved AS (
                    INSERT INTO corrections (
                        user_id, target_language, position, original, corrected, explanation, category
                    )
                    SELECT session.user_id, session.target_language, %s, %s, %s, %s, %s
                    FROM chat_turns AS turn
                    JOIN sessions AS session ON session.id = turn.session_id
                    WHERE turn.id = %s
                    RETURNING id
                )
                INSERT INTO chat_turn_corrections (turn_id, correction_id)
                SELECT %s, id FROM saved
                """,
                (position, correction.original, correction.corrected, correction.explanation,
                 correction.category.value, turn_id, turn_id),
            )
