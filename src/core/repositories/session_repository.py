from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel


class SessionSummary(BaseModel):
    id: UUID
    language: Literal["de"]
    created_at: datetime
    last_activity_at: datetime


class TranscriptMessage(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    text: str
    created_at: datetime


class SessionDetail(SessionSummary):
    transcript: list[TranscriptMessage]


class SessionRepository(Protocol):
    def create(self, learner_id: UUID) -> SessionSummary: ...

    def list_for_learner(self, learner_id: UUID) -> list[SessionSummary]: ...

    def find(self, learner_id: UUID, session_id: UUID) -> SessionDetail | None: ...
