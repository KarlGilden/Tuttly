from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

from ...models.analytics.token_usage import GenerationMetadata
from ...models.review.correction import Correction
from ..review_repository import ReviewRepository, StoredReview


class PostgresReviewRepository(ReviewRepository):
    def __init__(self, connection: Connection[DictRow]) -> None:
        self.connection = connection

    @contextmanager
    def lock_request(
        self, user_id: UUID, request_id: UUID, text: str
    ) -> Iterator[StoredReview]:
        with self.connection.transaction():
            self.connection.execute(
                """
                INSERT INTO reviews (user_id, request_id, submitted_text)
                VALUES (%s, %s, %s) ON CONFLICT (user_id, request_id) DO NOTHING
                """,
                (user_id, request_id, text),
            )
            row = self.connection.execute(
                """
                SELECT submitted_text, completed FROM reviews
                WHERE user_id = %s AND request_id = %s FOR UPDATE
                """,
                (user_id, request_id),
            ).fetchone()
            if row is None:
                raise RuntimeError("Review request could not be locked")

            corrections = None
            if row["completed"] and row["submitted_text"] == text:
                rows = self.connection.execute(
                    """
                    SELECT original, corrected, explanation, category FROM corrections
                    WHERE user_id = %s AND request_id = %s ORDER BY position
                    """,
                    (user_id, request_id),
                )
                corrections = [Correction.model_validate(item) for item in rows]
            yield StoredReview(row["submitted_text"], corrections)

    def save_attempt(
        self,
        user_id: UUID,
        request_id: UUID,
        metadata: GenerationMetadata,
        corrections: list[Correction] | None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO review_attempts (
                user_id, request_id, outcome, provider, model, latency_ms,
                input_tokens, output_tokens, total_tokens
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id, request_id, "failed" if corrections is None else "succeeded",
                metadata.provider, metadata.model, metadata.latency_ms,
                metadata.input_tokens, metadata.output_tokens, metadata.total_tokens,
            ),
        )
        if corrections is None:
            return

        with self.connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO corrections
                    (user_id, request_id, position, original, corrected, explanation, category)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        user_id, request_id, position, correction.original,
                        correction.corrected, correction.explanation, correction.category.value,
                    )
                    for position, correction in enumerate(corrections)
                ],
            )
        self.connection.execute(
            """
            UPDATE reviews SET completed = true
            WHERE user_id = %s AND request_id = %s
            """,
            (user_id, request_id),
        )
