import argparse
import logging
import os
import sys

from dotenv import load_dotenv

from pathlib import Path
from chat_logger import close_log_terminal, setup_chat_logging
from src.core.services.tutor_service import TutorService


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

def main() -> int:
    # Configure logging...
    logger, terminal = setup_chat_logging()
    
    try:
        parser = argparse.ArgumentParser(description="Single-turn German tutor experiment")
        parser.add_argument("--provider", choices=["ollama", "openai"], default="openai")
        parser.add_argument("--model", help="Model name; or set OLLAMA_MODEL / OPENAI_MODEL")
        parser.add_argument("--text", help="Message; otherwise prompt once in the terminal")
        parser.add_argument("--timeout", type=float, default=120)
        parser.add_argument("--json", action="store_true", help="Print complete structured output")
        parser.add_argument("--debug", action="store_true", help="Include provider error details")
        
        args = parser.parse_args()
        
        model_name = args.model or os.getenv(f"{args.provider.upper()}_MODEL")
        
        if not model_name:
            parser.error("Specify --model or set the provider's MODEL environment variable.")
            
        if args.timeout <= 0:
            parser.error("--timeout must be positive.")
            
        tutor = TutorService.from_provider(
            provider=args.provider,
            model_name=model_name,
            timeout=args.timeout,
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            logger=logger,
            session_title="Talking about my day",
        )
            
        while True:
            text = input("\nYou: ").strip()

            if text.lower() == "/exit":
                break

            if not text:
                continue
            
            result = tutor.get_chat_response(text)
            
            print(f"\nTutor: {result.reply}")
            
            for correction in result.corrections:
                    logger.info(
                        "CORRECTION: %s → %s | %s",
                        correction.original,
                        correction.corrected,
                        correction.explanation,
                    )
                    
            chatbot = result.metadata.chatbot
            review = result.metadata.review
            logger.info(
                "Chatbot tokens | input: %s | output: %s",
                chatbot.input_tokens,
                chatbot.output_tokens,
            )
            logger.info(
                "Review tokens | input: %s | output: %s",
                review.input_tokens,
                review.output_tokens,
            )
                
        return 0
    
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.", file=sys.stderr)
        
        return 130
    except Exception as exc:
        print(
            f"Review failed ({type(exc).__name__}). Check dependencies, model name, "
            "provider connection/key, and structured-output support. "
            "No automatic retry or provider fallback was performed.",
            file=sys.stderr,
        )
        
        if args.debug:
            print(str(exc), file=sys.stderr)
            
        return 1
    finally:
        close_log_terminal(terminal)
        logging.shutdown()

if __name__ == "__main__":
    raise SystemExit(main())
