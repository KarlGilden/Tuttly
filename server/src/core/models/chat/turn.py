from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from ..review.correction import Correction


class SavedCorrection(Correction):
    id: UUID


class ReviewOutcome(BaseModel):
    status: Literal["succeeded", "failed"]
    error: Literal["review_generation_failed"] | None = None


class TranscriptMessage(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    text: str
    created_at: datetime


class ReplyOutcome(BaseModel):
    status: Literal["succeeded", "failed"]
    message: TranscriptMessage | None = None
    error: Literal["reply_generation_failed"] | None = None


class ChatTurn(BaseModel):
    user_message: TranscriptMessage
    reply: ReplyOutcome | None = None
    review: ReviewOutcome | None = None
    corrections: list[SavedCorrection] | None = None
