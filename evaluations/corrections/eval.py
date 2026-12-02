from collections import Counter
import json
from logging import Logger
from pathlib import Path

from evaluations.corrections.cases import CASES
from src.core.generation.kernel import Kernel
from src.core.generation.model import Model
from src.core.models.chat.session import Session
from src.core.services.tutor_service import ChatbotContent, ReviewerContent, TutorService


def run_evaluations(
    model: Model,
    logger: Logger,
    output_path: str = "evaluations/corrections/results/results.jsonl",
) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    passed = 0

    with path.open("w", encoding="utf-8") as file:
        for case in CASES:
            try:
                # Fresh conversation for every independent test case.   
                chatbot = Kernel[ChatbotContent](
                    model=model.with_structured_output(ChatbotContent),
                    provider=model.provider,
                    model_name=model.model_name,
                    logger=logger,
                )  
                
                reviewer = Kernel[ReviewerContent](
                    model=model.with_structured_output(ReviewerContent),
                    provider=model.provider,
                    model_name=model.model_name,
                    logger=logger,
                )  
                 
                tutor = TutorService(
                    chatbot=chatbot,
                    reviewer=reviewer,
                    session=Session(target_language="de"),
                    logger=logger,
                )
                
                result = tutor.get_chat_response(case.text)
                
                actual_count = len(result.corrections)
                
                count_matches = (
                    actual_count == case.expected_correction_count
                )

                categories_match = (
                    Counter(correction.category for correction in result.corrections)
                    == Counter(case.expected_categories)
                )

                success = count_matches and categories_match

                record = {
                    "case": case.name,
                    "input": case.text,
                    "passed_automated_check": success,
                    "count_matches": count_matches,
                    "expected_correction_count": (
                        case.expected_correction_count
                    ),
                    "actual_correction_count": actual_count,
                    "categories_match": categories_match,
                    "expected_categories": [
                        category.value for category in case.expected_categories
                    ],
                    "actual_categories": [
                        correction.category.value for correction in result.corrections
                    ],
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
