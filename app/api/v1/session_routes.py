from fastapi import APIRouter, status

from app.api.deps import ContainerDep, LearnerIdDep
from app.models.schemas.session_schema import (
    AnswerRequest,
    ChatRequest,
    SessionSummary,
    SessionView,
    StartSessionRequest,
)
from app.models.schemas.tutor_schema import TranscriptEntry

router = APIRouter(prefix="/learners/{student_id}/sessions", tags=["sessions"])


@router.get("")
def list_sessions(student_id: LearnerIdDep, container: ContainerDep) -> list[SessionSummary]:
    return container.tutoring.list_sessions(student_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def start_session(student_id: LearnerIdDep, request: StartSessionRequest, container: ContainerDep) -> SessionView:
    return container.tutoring.start_session(student_id, request.turn_budget)


@router.get("/{session_id}")
def get_session(student_id: LearnerIdDep, session_id: str, container: ContainerDep) -> SessionView:
    return container.tutoring.get_session(session_id, student_id)


@router.post("/{session_id}/answers")
def answer(student_id: LearnerIdDep, session_id: str, request: AnswerRequest, container: ContainerDep) -> SessionView:
    return container.tutoring.submit_answer(session_id, student_id, request.question_id, request.selected_index)


@router.post("/{session_id}/messages")
def chat(student_id: LearnerIdDep, session_id: str, request: ChatRequest, container: ContainerDep) -> SessionView:
    return container.tutoring.send_message(session_id, student_id, request.text)


@router.post("/{session_id}/end")
def end_session(student_id: LearnerIdDep, session_id: str, container: ContainerDep) -> SessionView:
    return container.tutoring.end_session(session_id, student_id)


@router.get("/{session_id}/history")
def history(student_id: LearnerIdDep, session_id: str, container: ContainerDep) -> list[TranscriptEntry]:
    return container.tutoring.history(session_id, student_id)
