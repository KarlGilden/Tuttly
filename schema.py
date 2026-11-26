from pydantic import BaseModel, ConfigDict, Field


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original: str = Field(description="Exact passage from the user's message.")
    corrected: str = Field(description="Minimal correction preserving intended meaning.")
    explanation: str = Field(description="Brief explanation in English.")


class TutorOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reply: str = Field(description="Natural conversational reply in German.")
    corrections: list[Correction] = Field(description="Clear errors only; empty if none.")


def validate_output(value: object, user_text: str) -> TutorOutput:
    output = TutorOutput.model_validate(value)
    if not output.reply.strip():
        raise ValueError("Model returned an empty reply.")
    for correction in output.corrections:
        if not correction.original.strip() or correction.original not in user_text:
            raise ValueError("Correction does not quote the submitted message.")
        if not correction.corrected.strip() or not correction.explanation.strip():
            raise ValueError("Model returned an incomplete correction.")
        if correction.original == correction.corrected:
            raise ValueError("Correction does not change the original passage.")
    return output
