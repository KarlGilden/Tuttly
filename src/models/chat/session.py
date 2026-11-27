from datetime import datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from src.models.chat.message import Message
from src.models.correction import Correction
from src.utils.date_time import utc_now


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    user_id: str | None = None  # Optional until you introduce auth.
    title: str | None = None
    target_language: str = "de"
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    messages: list[Message] = Field(default_factory=list)
    corrections: list[Correction] = Field(default_factory=list)

    def add_message(self, message: Message) -> None:
        self.messages.append(message)
        self.updated_at = utc_now()
        
    def add_correction(self, corrections: list[Correction]) -> None:
        self.corrections.extend(corrections)
        self.updated_at = utc_now()