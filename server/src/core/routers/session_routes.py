from uuid import UUID

from fastapi import APIRouter, HTTPException

from ..dependencies import UserId, SessionRepositoryDep
from ..repositories.session_repository import SessionDetail, SessionSummary

router = APIRouter(prefix="/sessions")


@router.post("", status_code=201)
def create_session(user_id: UserId, repository: SessionRepositoryDep) -> SessionSummary:
    return repository.create(user_id)


@router.get("")
def list_sessions(user_id: UserId, repository: SessionRepositoryDep) -> list[SessionSummary]:
    return repository.list_for_user(user_id)


@router.get("/{session_id}", response_model_exclude_none=True)
def reopen_session(
    session_id: UUID, user_id: UserId, repository: SessionRepositoryDep
) -> SessionDetail:
    session = repository.find(user_id, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    return session
