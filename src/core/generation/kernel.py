from dataclasses import dataclass
import logging
from time import perf_counter
from typing import Any, Generic, TypeVar

from langchain_core.language_models import LanguageModelInput
from langchain_core.runnables import Runnable

from ..models.analytics.token_usage import GenerationMetadata

T = TypeVar("T")


@dataclass
class KernelResult(Generic[T]):
    content: T
    metadata: GenerationMetadata


class ModelOutputError(ValueError):
    def __init__(self, message: str, metadata: GenerationMetadata) -> None:
        super().__init__(message)
        self.metadata = metadata


class Kernel(Generic[T]):
    def __init__(
        self,
        model: Runnable[LanguageModelInput,  dict[str, Any]],
        provider: str,
        model_name: str,
        logger: logging.Logger,
    ) -> None:
        self.model = model
        self.provider = provider
        self.model_name = model_name
        self.logger = logger

    def invoke(self, messages: LanguageModelInput) -> KernelResult[T]:
        started = perf_counter()

        try:
            response = self.model.invoke(messages)
        except Exception:
            self.logger.error(
                "Model call failed | provider=%s | model=%s | latency_ms=%.0f",
                self.provider,
                self.model_name,
                (perf_counter() - started) * 1000,
            )
            raise

        raw = response["raw"]
        usage = raw.usage_metadata or {}

        metadata = GenerationMetadata(
            latency_ms=(perf_counter() - started) * 1000,
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            total_tokens=usage.get("total_tokens"),
            provider=self.provider,
            model=self.model_name,
            response_metadata=raw.response_metadata,
        )
        
        if response["parsing_error"] is not None:
            raise ModelOutputError("Could not parse model output", metadata) from response[
                "parsing_error"
            ]

        if response["parsed"] is None:
            raise ModelOutputError("Model returned no parsed output", metadata)

        return KernelResult(
            content=response["parsed"],
            metadata=metadata,
        )
