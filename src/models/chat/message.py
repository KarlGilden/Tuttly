from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from src.models.analytics.token_usage import TokenUsage
from src.utils.date_time import utc_now


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID = Field(default_factory=uuid4)
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1)
    created_at: datetime = Field(default_factory=utc_now)

    # Generation metadata: normally only set on assistant messages.
    provider: str | None = None
    model: str | None = None
    prompt_version: str | None = None
    latency_ms: float | None = Field(default=None, ge=0)
    usage: TokenUsage | None = None