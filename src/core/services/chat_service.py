from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from typing import TypeVar
from uuid import UUID

from ..generation.kernel import Kernel, KernelResult, ModelOutputError
from ..models.analytics.token_usage import GenerationMetadata
from ..models.chat.turn import ChatTurn, ReviewOutcome
from ..repositories.session_repository import SessionRepository
from .tutor_service import TutorService


Content = TypeVar("Content")


class ChatSessionNotFound(Exception):
    pass


class ChatReplyFailed(Exception):
    pass


def _generate(
    invoke: Callable[[], KernelResult[Content]], kernel: Kernel[Content]
) -> tuple[Content | None, GenerationMetadata]:
    started = perf_counter()
    try:
        result = invoke()
    except ModelOutputError as error:
        return None, error.metadata
    except Exception:
        return None, GenerationMetadata(
            provider=kernel.provider,
            model=kernel.model_name,
            latency_ms=(perf_counter() - started) * 1000,
        )
    return result.content, result.metadata


class ChatService:
    def __init__(
        self, repository: SessionRepository, make_tutor: Callable[[], TutorService]
    ) -> None:
        self.repository = repository
        self.make_tutor = make_tutor

    def chat(self, user_id: UUID, session_id: UUID, text: str) -> ChatTurn:
        session = self.repository.find(user_id, session_id)
        if session is None:
            raise ChatSessionNotFound

        history = [(message.role, message.text) for message in session.transcript]
        tutor = self.make_tutor()
        with ThreadPoolExecutor(max_workers=2) as executor:
            reply_future = executor.submit(_generate, lambda: tutor.reply(history, text), tutor.chatbot)
            review_future = executor.submit(_generate, lambda: tutor.review(text), tutor.reviewer)
            reply, reply_metadata = reply_future.result()
            review, review_metadata = review_future.result()

        if review is None:
            outcome = ReviewOutcome(status="failed", corrections=[], error="review_generation_failed")
        else:
            outcome = ReviewOutcome(status="succeeded", corrections=review.corrections)
        turn = self.repository.save_turn(
            user_id, session_id, text, reply.reply if reply else None,
            outcome, reply_metadata, review_metadata,
        )
        if reply is None:
            raise ChatReplyFailed
        if turn is None:
            raise ChatSessionNotFound
        return turn
