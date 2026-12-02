from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from ..dependencies import ChatServiceDep, UserId
from ..models.chat.turn import ChatTurn
from ..services.chat_service import ChatReplyFailed, ChatSessionNotFound
from ..services.review_service import ReviewUnavailable


router = APIRouter(prefix="/chat")


class ChatRequest(BaseModel):
    session_id: UUID
    text: str

    @field_validator("text")
    @classmethod
    def validate_text(cls, text: str) -> str:
        if not text.strip() or "\x00" in text:
            raise ValueError("Enter nonblank message text without NUL characters")
        return text


@router.post("", response_model_exclude_none=True)
def chat(request: ChatRequest, user_id: UserId, service: ChatServiceDep) -> ChatTurn:
    try:
        return service.chat(user_id, request.session_id, request.text)
    except ChatSessionNotFound as error:
        raise HTTPException(404, "Session not found") from error
    except ChatReplyFailed as error:
        raise HTTPException(502, "Reply generation failed") from error
    except ReviewUnavailable as error:
        raise HTTPException(503, "Chat generation is unavailable") from error
