import os
from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, HTTPException
from psycopg.rows import DictRow, dict_row

from .repositories.postgres_session_repository import PostgresSessionRepository
from .repositories.session_repository import SessionRepository

LOCAL_LEARNER_ID = UUID("00000000-0000-0000-0000-000000000001")


def get_learner_id() -> UUID:
    return LOCAL_LEARNER_ID


def get_session_repository() -> Iterator[SessionRepository]:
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
        yield PostgresSessionRepository(connection)


LearnerId = Annotated[UUID, Depends(get_learner_id)]
SessionRepositoryDep = Annotated[SessionRepository, Depends(get_session_repository)]
