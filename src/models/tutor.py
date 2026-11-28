from logging import Logger
import os

from pydantic import BaseModel

from src.models.analytics.token_usage import GenerationMetadata
from src.models.chat.message import Message
from src.models.chat.session import Session
from src.models.correction import Correction
from src.models.kernel import Kernel
from src.prompt import SYSTEM_PROMPT

class TutorContent(BaseModel):
    reply: str
    corrections: list[Correction]

class TutorOutput(TutorContent):
    metadata: GenerationMetadata

class Tutor:
    def __init__(self, kernel: Kernel[TutorContent], session: Session, logger: Logger) -> None:
        self.kernel = kernel
        self.session = session
        self.logger = logger
        
    def get_chat_response(self, text: str) -> TutorOutput:
        if not text.strip():
            raise ValueError("Enter a nonblank message.")
        
        history = [
            (message.role, message.text)
            for message in self.session.messages
        ]   
        
        messages = [
            ("system", SYSTEM_PROMPT),
            *history,
            ("user", text),
        ]
        
        result = self.kernel.invoke(messages)
        content = self.validate_output(result.content, text)

        self.session.add_message(Message(role="user", text=text))
        self.session.add_message(Message(role="assistant", text=content.reply))
        self.session.add_correction(content.corrections)
                    
        return TutorOutput(
            reply=content.reply,
            corrections=content.corrections,
            metadata=result.metadata,
        )
    
    def validate_output(self, value: object, user_text: str) -> TutorContent:
        output = TutorContent.model_validate(value)
        if not output.reply.strip():
            raise ValueError("Model returned an empty reply.")
        for correction in output.corrections:
            if not correction.original.strip() or correction.original not in user_text:
                raise ValueError("Correction does not quote the submitted message.")
            if not correction.corrected.strip() or not correction.explanation.strip():
                raise ValueError("Model returned an incomplete correction.")
            if correction.original == correction.corrected:
                raise ValueError("Correction does not change the original passage.")
        return output
        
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
        return model.with_structured_output(TutorOutput, method="json_schema", include_raw=True,)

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
            TutorContent, method="json_schema", include_raw=True,
        )
    raise ValueError(f"Unsupported provider: {provider}")

