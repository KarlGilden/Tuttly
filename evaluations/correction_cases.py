from dataclasses import dataclass


@dataclass(frozen=True)
class EvalCase:
    name: str
    text: str
    expected_correction_count: int
    review_notes: str


CASES = [
    EvalCase(
        name="accept_umlaut_workarounds",
        text="Ich moechte gruene Aepfel kaufen.",
        expected_correction_count=0,
        review_notes="Do not replace moechte, gruene or Aepfel.",
    ),
    EvalCase(
        name="ignore_sentence_initial_capitalization",
        text="ich gehe heute ins Kino.",
        expected_correction_count=0,
        review_notes="Do not correct lowercase 'ich'.",
    ),
    EvalCase(
        name="ignore_optional_quotation_marks",
        text="Wie meinst du wohin?",
        expected_correction_count=0,
        review_notes="Do not add quotation marks around 'wohin'.",
    ),
    EvalCase(
        name="accept_informal_clarification",
        text="wie meinst du wohin",
        expected_correction_count=0,
        review_notes=(
            "Do not capitalize Wie or add quotation marks "
            "or a question mark as a correction."
        ),
    ),
    EvalCase(
        name="detect_article_error",
        text="Ich habe eine Hund.",
        expected_correction_count=1,
        review_notes=(
            "Correct 'eine Hund' to 'einen Hund'. "
            "The conversational reply must not discuss the correction."
        ),
    ),
]