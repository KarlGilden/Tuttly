import logging
import os

from dotenv import load_dotenv

# Adjust these imports to your project.
from chat_logger import setup_chat_logging
from evaluations.eval import run_evaluations
from src.models.chat.session import Session
from src.models.kernel import Kernel
from src.models.tutor import Tutor, TutorContent, create_model


def main() -> None:
    load_dotenv()

    provider = os.getenv("PROVIDER", "openai")
    model_name = os.getenv(f"{provider.upper()}_MODEL")

    if not model_name:
        raise ValueError(
            f"Set {provider.upper()}_MODEL in your .env file."
        )

    logger, _ = setup_chat_logging(
        log_path="evaluations/evaluation.log",
        open_terminal=False,
    )

    try:
        model = create_model(
            provider=provider,
            model_name=model_name,
            timeout=120,
            base_url=os.getenv(
                "OLLAMA_BASE_URL",
                "http://localhost:11434",
            ),
        )

        kernel = Kernel[TutorContent](
            model=model,
            provider=provider,
            model_name=model_name,
            logger=logger,
        )

        def make_tutor() -> Tutor:
            return Tutor(
                kernel=kernel,
                session=Session(target_language="de"),
                logger=logger,
            )

        run_evaluations(make_tutor)

    finally:
        logging.shutdown()


if __name__ == "__main__":
    main()