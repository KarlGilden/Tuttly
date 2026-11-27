from pydantic import BaseModel, ConfigDict, Field

from src.models.correction import Correction

class TutorOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reply: str = Field(description="Natural conversational reply in German.")
    corrections: list[Correction] = Field(description="Clear errors only; empty if none.")
