import json
from collections.abc import Callable
from pathlib import Path
from venv import logger

# Adjust this import to your project.
from evaluations.correction_cases import CASES
from src.models import kernel
from src.models.chat.session import Session
from src.models.tutor import Tutor

def make_tutor() -> Tutor:
    return Tutor(
        kernel=kernel,
        session=Session(target_language="de"),
        logger=logger,
    )


def run_evaluations(
    make_tutor: Callable[[], Tutor],
    output_path: str = "evaluations/results.jsonl",
) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    passed = 0

    with path.open("w", encoding="utf-8") as file:
        for case in CASES:
            try:
                # Fresh conversation for every independent test case.
                tutor = make_tutor()
                result = tutor.get_chat_response(case.text)

                actual_count = len(result.corrections)
                success = actual_count == case.expected_correction_count

                record = {
                    "case": case.name,
                    "input": case.text,
                    "passed_automated_check": success,
                    "expected_correction_count": (
                        case.expected_correction_count
                    ),
                    "actual_correction_count": actual_count,
                    "result": result.model_dump(mode="json"),
                    "review_notes": case.review_notes,
                    "human_review_passed": None,
                }

                print(f"\n{'PASS' if success else 'FAIL'}: {case.name}")
                print(f"Reply: {result.reply}")

                for correction in result.corrections:
                    print(
                        f"Correction: {correction.original}"
                        f" → {correction.corrected}"
                    )

                passed += int(success)

            except Exception as error:
                record = {
                    "case": case.name,
                    "input": case.text,
                    "passed_automated_check": False,
                    "error": f"{type(error).__name__}: {error}",
                }

                print(f"\nERROR: {case.name}: {error}")

            file.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"\nAutomated checks passed: {passed}/{len(CASES)}")
    print(f"Full results: {path}")