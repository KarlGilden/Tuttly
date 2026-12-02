import os
from logging import getLogger
from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, HTTPException
from psycopg.rows import DictRow, dict_row

from .auth import require_provider_user_id
from .repositories.infrastructure.postgres_session_repository import PostgresSessionRepository
from .repositories.infrastructure.postgres_review_repository import PostgresReviewRepository
from .repositories.infrastructure.postgres_user_repository import PostgresUserRepository
from .repositories.session_repository import SessionRepository
from .services.chat_service import ChatService
from .services.review_service import ReviewService, ReviewUnavailable
from .services.tutor_service import TutorService


def get_database() -> Iterator[psycopg.Connection[DictRow]]:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=503, detail="Session storage is unavailable")

    try:
        connection = psycopg.Connection[DictRow].connect(
            database_url, row_factory=dict_row, connect_timeout=5, autocommit=True
        )
    except (psycopg.OperationalError, psycopg.ProgrammingError) as error:
        raise HTTPException(status_code=503, detail="Session storage is unavailable") from error

    with connection:
        yield connection


Database = Annotated[psycopg.Connection[DictRow], Depends(get_database)]


def get_user_id(
    provider_user_id: Annotated[str, Depends(require_provider_user_id)],
    database: Database,
) -> UUID:
    return PostgresUserRepository(database).resolve_provider_user(provider_user_id)


def get_session_repository(database: Database) -> SessionRepository:
    return PostgresSessionRepository(database)


def make_review_tutor() -> TutorService:
    provider = os.getenv("REVIEW_PROVIDER", "openai")
    model = os.getenv(f"{provider.upper()}_MODEL")
    if not model:
        raise ReviewUnavailable
    try:
        return TutorService.from_provider(
            provider=provider,
            model_name=model,
            timeout=30,
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            logger=getLogger(__name__),
        )
    except ValueError as error:
        raise ReviewUnavailable from error


def get_review_service(database: Database) -> ReviewService:
    return ReviewService(PostgresReviewRepository(database), make_review_tutor)


UserId = Annotated[UUID, Depends(get_user_id)]
SessionRepositoryDep = Annotated[SessionRepository, Depends(get_session_repository)]
ReviewServiceDep = Annotated[ReviewService, Depends(get_review_service)]


def get_chat_service(repository: SessionRepositoryDep) -> ChatService:
    return ChatService(repository, make_review_tutor)


ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
