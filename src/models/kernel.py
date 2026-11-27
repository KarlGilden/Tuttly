from typing import Generic, TypeVar

from langchain_core.language_models import LanguageModelInput
from langchain_core.runnables import Runnable

Output = TypeVar("Output")

class Kernel(Generic[Output]):
    def __init__(
        self,
        model: Runnable[LanguageModelInput, Output],
    ) -> None:
        self.model = model

    def invoke(self, messages: LanguageModelInput) -> Output:
        return self.model.invoke(messages)