import argparse
import json
import os
import sys

from dotenv import load_dotenv

from pathlib import Path

from tutor import create_model, review

load_dotenv(Path(__file__).resolve().parent / ".env")

def main() -> int:
    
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

    try:
        text = args.text if args.text is not None else input("You: ")
        
        if not text.strip():
            parser.error("Enter a nonblank message.")
            
        model = create_model(
            args.provider, model_name, args.timeout,
            os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        )
        
        result = review(model, text)
        
        if args.json:
            print(result.model_dump_json(indent=2))
        else:
            print(f"\nTutor: {result.reply}")
            print("\n[Corrections — developer view; not part of the tutor reply]")
            print(json.dumps(
                [item.model_dump() for item in result.corrections],
                ensure_ascii=False, indent=2,
            ))
            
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


if __name__ == "__main__":
    raise SystemExit(main())
