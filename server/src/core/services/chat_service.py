from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from typing import TypeVar
from uuid import UUID

from psycopg import Error as DatabaseError

from ..generation.kernel import Kernel, KernelResult, ModelOutputError
from ..models.analytics.token_usage import GenerationMetadata
from ..models.chat.turn import ChatTurn, TranscriptMessage
from ..repositories.session_repository import Component, Generation, SessionRepository, TurnWork, TurnWriteConflict
from .review_service import ReviewUnavailable
from .tutor_service import TutorService


Content = TypeVar("Content")


class ChatSessionNotFound(Exception):
    pass


class ChatSaveUnconfirmed(Exception):
    def __init__(self, message: TranscriptMessage | None = None) -> None:
        self.message = message


class ChatGenerationUnavailable(Exception):
    def __init__(self, message: TranscriptMessage) -> None:
        self.message = message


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
        try:
            work = self.repository.start_turn(user_id, session_id, text)
        except DatabaseError as error:
            raise ChatSaveUnconfirmed from error
        if work is None:
            raise ChatSessionNotFound
        return self._run(work)

    def retry(self, user_id: UUID, turn_id: UUID, component: Component) -> ChatTurn:
        try:
            work = self.repository.retry_turn(user_id, turn_id, component)
        except DatabaseError as error:
            raise ChatSaveUnconfirmed from error
        if work is None:
            raise ChatSessionNotFound
        return self._run(work)

    def _run(self, work: TurnWork) -> ChatTurn:
        try:
            tutor = self.make_tutor()
        except ReviewUnavailable as error:
            self._finish(work, {component: Generation(None, None) for component in work.attempts})
            raise ChatGenerationUnavailable(work.message) from error
        text = work.message.text
        results: dict[Component, Generation] = {}
        with ThreadPoolExecutor(max_workers=2) as executor:
            reply_future = None
            review_future = None
            if "reply" in work.attempts:
                reply_future = executor.submit(_generate, lambda: tutor.reply(work.history, text), tutor.chatbot)
            if "review" in work.attempts:
                review_future = executor.submit(_generate, lambda: tutor.review(text), tutor.reviewer)
            if reply_future is not None:
                reply, metadata = reply_future.result()
                results["reply"] = Generation(metadata, reply.reply if reply is not None else None)
            if review_future is not None:
                review, metadata = review_future.result()
                results["review"] = Generation(metadata, review.corrections if review is not None else None)
        return self._finish(work, results)

    def _finish(self, work: TurnWork, results: dict[Component, Generation]) -> ChatTurn:
        try:
            return self.repository.finish_turn(work, results)
        except (DatabaseError, TurnWriteConflict) as error:
            raise ChatSaveUnconfirmed(work.message) from error
