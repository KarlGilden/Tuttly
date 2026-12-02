from logging import Logger
from typing import Self

from pydantic import BaseModel

from ..generation.prompt import CHATBOT_PROMPT, REVIEW_PROMPT
from ..generation.kernel import Kernel, KernelResult, ModelOutputError
from ..generation.model import Model
from ..models.analytics.token_usage import GenerationMetadata
from ..models.chat.message import Message
from ..models.chat.session import Session
from ..models.review.correction import Correction

class ChatbotContent(BaseModel):
    reply: str

class ReviewerContent(BaseModel):
    corrections: list[Correction]
    
class TutorMetadata(BaseModel):
    chatbot: GenerationMetadata
    review: GenerationMetadata
    
class TutorOutput(ChatbotContent, ReviewerContent):
    metadata: TutorMetadata

class TutorService:
    def __init__(self, chatbot: Kernel[ChatbotContent], reviewer: Kernel[ReviewerContent], session: Session, logger: Logger) -> None:
        self.chatbot = chatbot
        self.reviewer = reviewer
        self.session = session
        self.logger = logger

    @classmethod
    def from_provider(
        cls,
        *,
        provider: str,
        model_name: str,
        timeout: float,
        ollama_base_url: str,
        logger: Logger,
        session_title: str | None = None,
    ) -> Self:
        model = Model(provider, model_name, timeout, ollama_base_url)
        chatbot = Kernel[ChatbotContent](
            model.with_structured_output(ChatbotContent), provider, model_name, logger
        )
        reviewer = Kernel[ReviewerContent](
            model.with_structured_output(ReviewerContent), provider, model_name, logger
        )
        return cls(chatbot, reviewer, Session(title=session_title), logger)
        
    def get_chat_response(self, text: str) -> TutorOutput:
        if not text.strip():
            raise ValueError("Enter a nonblank message.")
        
        history = [
            (message.role, message.text)
            for message in self.session.messages
        ]   
        
        chat_messages = [
            ("system", CHATBOT_PROMPT),
            *history,
            ("user", text),
        ]
        
        chatbot_reponse = self.chatbot.invoke(chat_messages)
        review_response = self.reviewer.invoke(self.review_messages(text))
        
        chatbot_content = self.validate_response(chatbot_reponse.content)
        review_content = self.validate_corrections(review_response.content, text)
                
        self.session.add_message(Message(role="user", text=text))
        self.session.add_message(Message(role="assistant", text=chatbot_content.reply))
        self.session.add_correction(review_content.corrections)
                    
        return TutorOutput(
            reply=chatbot_content.reply,
            corrections=review_content.corrections,
            metadata=TutorMetadata(chatbot=chatbot_reponse.metadata, review=review_response.metadata),
        )
    
    def review(self, text: str) -> KernelResult[ReviewerContent]:
        result = self.reviewer.invoke(self.review_messages(text))
        try:
            content = self.validate_corrections(result.content, text)
        except ValueError as error:
            raise ModelOutputError("Invalid corrections", result.metadata) from error
        return KernelResult(content, result.metadata)

    @staticmethod
    def review_messages(text: str) -> list[tuple[str, str]]:
        return [("system", REVIEW_PROMPT), ("user", text)]

    def validate_response(self, value: object) -> ChatbotContent:
        output = ChatbotContent.model_validate(value)
        if not output.reply.strip():
            raise ValueError("Model returned an empty reply.")
        return output
    
    def validate_corrections(self, value: object, user_text: str) -> ReviewerContent:
        output = ReviewerContent.model_validate(value)
        for correction in output.corrections:
            if not correction.original.strip() or correction.original not in user_text:
                raise ValueError("Correction does not quote the submitted message.")
            if not correction.corrected.strip() or not correction.explanation.strip():
                raise ValueError("Model returned an incomplete correction.")
            if correction.original == correction.corrected:
                raise ValueError("Correction does not change the original passage.")
        return output

