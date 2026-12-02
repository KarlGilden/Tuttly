from uuid import UUID

from fastapi import APIRouter, HTTPException

from ..dependencies import LearnerId, SessionRepositoryDep
from ..repositories.session_repository import SessionDetail, SessionSummary

router = APIRouter(prefix="/sessions")


@router.post("", status_code=201)
def create_session(learner_id: LearnerId, repository: SessionRepositoryDep) -> SessionSummary:
    return repository.create(learner_id)


@router.get("")
def list_sessions(learner_id: LearnerId, repository: SessionRepositoryDep) -> list[SessionSummary]:
    return repository.list_for_learner(learner_id)


@router.get("/{session_id}")
def reopen_session(
    session_id: UUID, learner_id: LearnerId, repository: SessionRepositoryDep
) -> SessionDetail:
    session = repository.find(learner_id, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    return session
