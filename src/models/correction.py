from pydantic import BaseModel, ConfigDict, Field


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original: str = Field(description="Exact passage from the user's message.")
    corrected: str = Field(description="Minimal correction preserving intended meaning.")
    explanation: str = Field(description="Brief explanation in English.")