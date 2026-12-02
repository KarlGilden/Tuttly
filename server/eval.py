import logging
import os

from dotenv import load_dotenv

# Adjust these imports to your project.
from chat_logger import setup_chat_logging
from evaluations.corrections.eval import run_evaluations
from src.core.generation.model import Model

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
        model = Model(
            provider=provider,
            model_name=model_name,
            timeout=120,
            base_url="http://localhost:11434",
        )
        
        run_evaluations(model, logger)

    finally:
        logging.shutdown()


if __name__ == "__main__":
    main()
