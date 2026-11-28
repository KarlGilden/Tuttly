from pydantic import BaseModel, Field


class TokenUsage(BaseModel):
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    
class GenerationMetadata(BaseModel):
    latency_ms: float
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    provider: str
    model: str
    response_metadata: dict = Field(default_factory=dict)