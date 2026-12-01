from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class MistakeCategory(str, Enum):
    WORD_ORDER = "grammar:word_order"
    CASE = "grammar:case"
    GENDER = "grammar:gender"
    AGREEMENT = "grammar:agreement"
    CONJUGATION = "grammar:conjugation"
    TENSE = "grammar:tense"
    ARTICLE = "grammar:article"
    PREPOSITION = "grammar:preposition"
    GRAMMAR_OTHER = "grammar:other"
    WORD_CHOICE = "word_choice"
    SPELLING = "spelling"
    UNCERTAIN = "uncertain"

class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original: str = Field(description="Exact passage from the user's message.")
    corrected: str = Field(description="Minimal correction preserving intended meaning.")
    explanation: str = Field(description="Brief explanation in English.")
    category: MistakeCategory = Field(
        description="The single category that best explains this correction."
    )