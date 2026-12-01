from logging import Logger

from pydantic import BaseModel

from src.models.analytics.token_usage import GenerationMetadata
from src.models.chat.message import Message
from src.models.chat.session import Session
from src.models.correction import Correction
from src.models.kernel import Kernel
from src.prompt import CHATBOT_PROMPT, REVIEW_PROMPT

class ChatbotContent(BaseModel):
    reply: str

class ReviewerContent(BaseModel):
    corrections: list[Correction]
    
class TutorMetadata(BaseModel):
    chatbot: GenerationMetadata
    review: GenerationMetadata
    
class TutorOutput(ChatbotContent, ReviewerContent):
    metadata: TutorMetadata

class Tutor:
    def __init__(self, chatbot: Kernel[ChatbotContent], reviewer: Kernel[ReviewerContent], session: Session, logger: Logger) -> None:
        self.chatbot = chatbot
        self.reviewer = reviewer
        self.session = session
        self.logger = logger
        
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
        
        correction_messages = [
            ("system", REVIEW_PROMPT),
            ("user", text),
        ]
        
        chatbot_reponse = self.chatbot.invoke(chat_messages)
        review_response = self.reviewer.invoke(correction_messages)
        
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

