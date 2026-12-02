from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from ..dependencies import ReviewServiceDep, UserId
from ..models.review.correction import Correction
from ..services.review_service import ReviewConflict, ReviewFailed, ReviewUnavailable


router = APIRouter(prefix="/review")


class ReviewRequest(BaseModel):
    request_id: UUID
    text: str

    @field_validator("text")
    @classmethod
    def validate_text(cls, text: str) -> str:
        if not text.strip() or "\x00" in text:
            raise ValueError("Enter nonblank review text without NUL characters")
        return text


class ReviewResponse(BaseModel):
    corrections: list[Correction]


@router.post("")
def review(request: ReviewRequest, user_id: UserId, service: ReviewServiceDep) -> ReviewResponse:
    try:
        corrections = service.review(user_id, request.request_id, request.text)
    except ReviewConflict as error:
        raise HTTPException(409, "Request ID already used for different text") from error
    except ReviewFailed as error:
        raise HTTPException(502, "Review generation failed") from error
    except ReviewUnavailable as error:
        raise HTTPException(503, "Review generation is unavailable") from error
    return ReviewResponse(corrections=corrections)
