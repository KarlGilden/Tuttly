from collections.abc import Callable
from time import perf_counter
from uuid import UUID

from ..generation.kernel import ModelOutputError
from ..models.analytics.token_usage import GenerationMetadata
from ..models.review.correction import Correction
from ..repositories.review_repository import ReviewRepository
from .tutor_service import TutorService


class ReviewConflict(Exception):
    pass


class ReviewFailed(Exception):
    pass


class ReviewUnavailable(Exception):
    pass


class ReviewService:
    def __init__(
        self, repository: ReviewRepository, make_tutor: Callable[[], TutorService]
    ) -> None:
        self.repository = repository
        self.make_tutor = make_tutor

    def review(self, user_id: UUID, request_id: UUID, text: str) -> list[Correction]:
        with self.repository.lock_request(user_id, request_id, text) as stored:
            if stored.text != text:
                raise ReviewConflict
            if stored.corrections is not None:
                return stored.corrections

            tutor = self.make_tutor()
            started = perf_counter()
            corrections = None
            try:
                result = tutor.review(text)
            except ModelOutputError as error:
                metadata = error.metadata
            except Exception:
                metadata = GenerationMetadata(
                    provider=tutor.reviewer.provider,
                    model=tutor.reviewer.model_name,
                    latency_ms=(perf_counter() - started) * 1000,
                )
            else:
                metadata = result.metadata
                corrections = result.content.corrections
            self.repository.save_attempt(user_id, request_id, metadata, corrections)

        if corrections is None:
            raise ReviewFailed
        return corrections
