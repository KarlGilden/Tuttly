from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel

from ..models.analytics.token_usage import GenerationMetadata
from ..models.chat.turn import ChatTurn, TranscriptMessage
from ..models.review.correction import Correction


Component = Literal["reply", "review"]


class RetryUnavailable(Exception):
    pass


class TurnWriteConflict(Exception):
    pass


@dataclass(frozen=True)
class TurnWork:
    message: TranscriptMessage
    attempts: dict[Component, UUID]
    history: list[tuple[str, str]]


@dataclass(frozen=True)
class Generation:
    metadata: GenerationMetadata | None
    output: str | list[Correction] | None


class SessionSummary(BaseModel):
    id: UUID
    language: Literal["de"]
    created_at: datetime
    last_activity_at: datetime


class SessionDetail(SessionSummary):
    transcript: list[TranscriptMessage]
    turns: list[ChatTurn]


class SessionRepository(Protocol):
    def create(self, user_id: UUID) -> SessionSummary: ...

    def list_for_user(self, user_id: UUID) -> list[SessionSummary]: ...

    def find(self, user_id: UUID, session_id: UUID) -> SessionDetail | None: ...

    def start_turn(self, user_id: UUID, session_id: UUID, text: str) -> TurnWork | None: ...

    def retry_turn(
        self, user_id: UUID, turn_id: UUID, component: Component
    ) -> TurnWork | None: ...

    def finish_turn(self, work: TurnWork, results: dict[Component, Generation]) -> ChatTurn: ...
