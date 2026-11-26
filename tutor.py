import os

from prompt import SYSTEM_PROMPT
from schema import TutorOutput, validate_output


def create_model(provider: str, model_name: str, timeout: float, base_url: str):
    if provider == "ollama":
        from langchain_ollama import ChatOllama

        model = ChatOllama(
            model=model_name,
            base_url=base_url,
            temperature=0,
            num_ctx=4096,
            num_predict=2048,
            client_kwargs={"timeout": timeout},
        )
        return model.with_structured_output(TutorOutput, method="json_schema")

    if provider == "openai":
        if not os.getenv("OPENAI_API_KEY"):
            raise ValueError("Set OPENAI_API_KEY before using OpenAI.")
        from langchain_openai import ChatOpenAI

        model = ChatOpenAI(
            model=model_name,
            timeout=timeout,
            max_retries=0,
            max_completion_tokens=4096,
        )
        return model.with_structured_output(
            TutorOutput, method="json_schema", strict=True
        )
    raise ValueError(f"Unsupported provider: {provider}")


def review(model, text: str) -> TutorOutput:
    if not text.strip():
        raise ValueError("Enter a nonblank message.")
    result = model.invoke([
        ("system", SYSTEM_PROMPT),
        ("human", text),
    ])
    return validate_output(result, text)
