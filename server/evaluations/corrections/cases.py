from dataclasses import dataclass

from core.models.review.correction import MistakeCategory


@dataclass(frozen=True)
class EvalCase:
    name: str
    text: str
    expected_correction_count: int
    expected_categories: tuple[MistakeCategory, ...]
    review_notes: str

    def __post_init__(self) -> None:
        if len(self.expected_categories) != self.expected_correction_count:
            raise ValueError(
                f"{self.name}: category count must match correction count."
            )


CASES = [
    # Accepted writing conventions: no corrections.
    EvalCase(
        name="accept_umlaut_workarounds",
        text="Ich moechte gruene Aepfel kaufen.",
        expected_correction_count=0,
        expected_categories=(),
        review_notes="Do not replace moechte, gruene or Aepfel.",
    ),
    EvalCase(
        name="ignore_sentence_initial_capitalization",
        text="ich gehe heute ins Kino.",
        expected_correction_count=0,
        expected_categories=(),
        review_notes="Do not correct lowercase 'ich'.",
    ),
    EvalCase(
        name="ignore_optional_quotation_marks",
        text="Wie meinst du wohin?",
        expected_correction_count=0,
        expected_categories=(),
        review_notes="Do not add quotation marks around 'wohin'.",
    ),
    EvalCase(
        name="accept_informal_clarification",
        text="wie meinst du wohin",
        expected_correction_count=0,
        expected_categories=(),
        review_notes=(
            "Do not capitalize Wie or add quotation marks "
            "or a question mark."
        ),
    ),

    # One example for each category.
    EvalCase(
        name="detect_word_order",
        text="Ich bleibe zu Hause, weil ich bin krank.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.WORD_ORDER,),
        review_notes="Correct 'weil ich bin krank' to 'weil ich krank bin'.",
    ),
    EvalCase(
        name="detect_case",
        text="Ich gehe mit den Hund spazieren.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.CASE,),
        review_notes=(
            "Correct 'mit den Hund' to 'mit dem Hund'. "
            "Mit requires dative; retain the singular meaning."
        ),
    ),
    EvalCase(
        name="detect_gender",
        text="Der Mädchen lacht.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.GENDER,),
        review_notes=(
            "Correct 'Der Mädchen' to 'Das Mädchen'. "
            "Mädchen is neuter; the subject is nominative."
        ),
    ),
    EvalCase(
        name="detect_agreement",
        text="Ich kaufe zwei rotes Autos.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.AGREEMENT,),
        review_notes=(
            "Correct 'zwei rotes Autos' to 'zwei rote Autos'. "
            "The adjective must agree with the plural noun phrase."
        ),
    ),
    EvalCase(
        name="detect_conjugation",
        text="Du geht heute ins Kino.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.CONJUGATION,),
        review_notes=(
            "Correct 'Du geht' to 'Du gehst'. "
            "Use conjugation rather than the broader agreement category."
        ),
    ),
    EvalCase(
        name="detect_tense",
        text=(
            "Ich erzähle von einer abgeschlossenen Reise im letzten Jahr: "
            "Damals werde ich drei Wochen in Berlin verbringen."
        ),
        expected_correction_count=1,
        expected_categories=(MistakeCategory.TENSE,),
        review_notes=(
            "Replace the future construction with a past construction, "
            "such as 'Damals habe ich drei Wochen in Berlin verbracht.' "
            "The context establishes a completed trip, not a past plan."
        ),
    ),
    EvalCase(
        name="detect_article",
        text="Ich habe einen Durst.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.ARTICLE,),
        review_notes=(
            "Correct 'einen Durst' to 'Durst' in this neutral expression. "
            "The issue is the unnecessary article, not case or gender."
        ),
    ),
    EvalCase(
        name="detect_preposition",
        text="Ich interessiere mich auf Musik.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.PREPOSITION,),
        review_notes="Correct 'auf Musik' to 'für Musik'.",
    ),
    EvalCase(
        name="detect_other_grammar",
        text="Ich freue auf deinen Besuch.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.GRAMMAR_OTHER,),
        review_notes=(
            "Correct 'Ich freue' to 'Ich freue mich'. "
            "The missing reflexive pronoun has no dedicated category."
        ),
    ),
    EvalCase(
        name="detect_word_choice",
        text="Ich habe Durst und esse ein Glas Wasser.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.WORD_CHOICE,),
        review_notes=(
            "Replace 'esse' with 'trinke'. "
            "This is an incorrect verb choice, not a conjugation error."
        ),
    ),
    EvalCase(
        name="detect_spelling",
        text="Ich habe einen Hnud.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.SPELLING,),
        review_notes="Correct 'Hnud' to 'Hund'.",
    ),
    EvalCase(
        name="detect_ambiguous_article_error",
        text="Ich habe eine Hund.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.UNCERTAIN,),
        review_notes=(
            "Correct 'eine Hund' to 'einen Hund'. "
            "The error is clear, but this sentence alone does not reliably "
            "distinguish a gender error from an inflection error."
        ),
    ),

    # Ensure accepted formatting does not hide a genuine error.
    EvalCase(
        name="preserve_workaround_when_correcting_grammar",
        text="ich moechte gehen, weil ich bin muede.",
        expected_correction_count=1,
        expected_categories=(MistakeCategory.WORD_ORDER,),
        review_notes=(
            "Correct 'weil ich bin muede' to 'weil ich muede bin'. "
            "Preserve lowercase 'ich', moechte and muede."
        ),
    ),

    # Ensure multiple distinct categories can be returned.
    EvalCase(
        name="detect_multiple_categories",
        text="Du geht mit den Hund spazieren.",
        expected_correction_count=2,
        expected_categories=(
            MistakeCategory.CONJUGATION,
            MistakeCategory.CASE,
        ),
        review_notes=(
            "Return separate corrections for geht → gehst "
            "and den Hund → dem Hund."
        ),
    ),
]
