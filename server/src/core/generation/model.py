import os
from typing import Any, cast

from langchain_core.language_models import LanguageModelInput
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.runnables import Runnable
from pydantic import BaseModel


class Model:
    def __init__(
        self,
        provider: str,
        model_name: str,
        timeout: float,
        base_url: str,
    ) -> None:
        self.provider = provider
        self.model_name = model_name
        self.client: BaseChatModel

        if provider == "ollama":
            from langchain_ollama import ChatOllama

            self.client = ChatOllama(
                model=model_name,
                base_url=base_url,
                temperature=0,
                num_ctx=4096,
                num_predict=2048,
                client_kwargs={"timeout": timeout},
            )

        elif provider == "openai":
            if not os.getenv("OPENAI_API_KEY"):
                raise ValueError("Set OPENAI_API_KEY before using OpenAI.")

            from langchain_openai import ChatOpenAI

            self.client = ChatOpenAI(
                model=model_name,
                timeout=timeout,
                max_retries=0,
                max_completion_tokens=4096,
            )

        else:
            raise ValueError(f"Unsupported provider: {provider}")

    def with_structured_output(
        self, schema: type[BaseModel]
    ) -> Runnable[LanguageModelInput, dict[str, Any]]:
        model = self.client.with_structured_output(
            schema,
            method="json_schema",
            include_raw=True,
        )
        # LangChain returns a dictionary when include_raw is true.
        return cast("Runnable[LanguageModelInput, dict[str, Any]]", model)
