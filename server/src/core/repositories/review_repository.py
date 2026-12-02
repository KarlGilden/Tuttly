from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from ..models.analytics.token_usage import GenerationMetadata
from ..models.review.correction import Correction


@dataclass
class StoredReview:
    text: str
    corrections: list[Correction] | None


class ReviewRepository(Protocol):
    def lock_request(
        self, user_id: UUID, request_id: UUID, text: str
    ) -> AbstractContextManager[StoredReview]: ...

    def save_attempt(
        self,
        user_id: UUID,
        request_id: UUID,
        metadata: GenerationMetadata,
        corrections: list[Correction] | None,
    ) -> None: ...
