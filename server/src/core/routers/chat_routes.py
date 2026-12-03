from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from ..dependencies import ChatServiceDep, UserId
from ..models.chat.turn import ChatTurn
from ..repositories.session_repository import Component, RetryUnavailable
from ..services.chat_service import ChatGenerationUnavailable, ChatSaveUnconfirmed, ChatSessionNotFound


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
    except (ChatSaveUnconfirmed, ChatGenerationUnavailable) as error:
        raise request_error(error) from error


@router.post("/{turn_id}/retry/{component}", response_model_exclude_none=True)
def retry(turn_id: UUID, component: Component, user_id: UserId, service: ChatServiceDep) -> ChatTurn:
    try:
        return service.retry(user_id, turn_id, component)
    except ChatSessionNotFound as error:
        raise HTTPException(404, "Turn not found") from error
    except RetryUnavailable as error:
        raise HTTPException(409, "Component has no confirmed failure to retry") from error
    except (ChatSaveUnconfirmed, ChatGenerationUnavailable) as error:
        raise request_error(error) from error


def request_error(error: ChatSaveUnconfirmed | ChatGenerationUnavailable) -> HTTPException:
    detail = {
        "code": "chat_generation_unavailable" if isinstance(error, ChatGenerationUnavailable)
        else "chat_save_unconfirmed",
    }
    if error.message is not None:
        detail["user_message"] = error.message.model_dump(mode="json")
    return HTTPException(503, detail)
