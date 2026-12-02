from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from ..review.correction import Correction


class ReviewOutcome(BaseModel):
    status: Literal["succeeded", "failed"]
    corrections: list[Correction]
    error: Literal["review_generation_failed"] | None = None


class TranscriptMessage(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    text: str
    created_at: datetime
    review: ReviewOutcome | None = None


class ChatTurn(BaseModel):
    user_message: TranscriptMessage
    assistant_message: TranscriptMessage
