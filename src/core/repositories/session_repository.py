from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel

from ..models.analytics.token_usage import GenerationMetadata
from ..models.chat.turn import ChatTurn, ReviewOutcome, TranscriptMessage


class SessionSummary(BaseModel):
    id: UUID
    language: Literal["de"]
    created_at: datetime
    last_activity_at: datetime


class SessionDetail(SessionSummary):
    transcript: list[TranscriptMessage]


class SessionRepository(Protocol):
    def create(self, user_id: UUID) -> SessionSummary: ...

    def list_for_user(self, user_id: UUID) -> list[SessionSummary]: ...

    def find(self, user_id: UUID, session_id: UUID) -> SessionDetail | None: ...

    def save_turn(
        self,
        user_id: UUID,
        session_id: UUID,
        text: str,
        reply: str | None,
        review: ReviewOutcome,
        reply_metadata: GenerationMetadata,
        review_metadata: GenerationMetadata,
    ) -> ChatTurn | None: ...
