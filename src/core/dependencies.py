import os
from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, HTTPException
from psycopg.rows import DictRow, dict_row

from .auth import require_provider_user_id
from .repositories.infrastructure.postgres_session_repository import PostgresSessionRepository
from .repositories.infrastructure.postgres_user_repository import PostgresUserRepository
from .repositories.session_repository import SessionRepository


def get_database() -> Iterator[psycopg.Connection[DictRow]]:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise HTTPException(status_code=503, detail="Session storage is unavailable")

    try:
        connection = psycopg.Connection[DictRow].connect(
            database_url, row_factory=dict_row, connect_timeout=5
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


UserId = Annotated[UUID, Depends(get_user_id)]
SessionRepositoryDep = Annotated[SessionRepository, Depends(get_session_repository)]
