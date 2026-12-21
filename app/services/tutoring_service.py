"""Runs tutoring sessions on the LangGraph loop and keeps the long-term record in Postgres.

Each learner action resumes the graph from its checkpoint (thread id = session id) until the
next interrupt. New transcript entries are then appended to `conversation_messages`, and the
session row is updated with its turn count and the Planner/Diagnoser path.
"""

import threading
import uuid
from collections import defaultdict
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from app.constants.app import TRACE_INPUT_PREVIEW_CHARS
from app.constants.tutoring import GRAPH_RECURSION_LIMIT, PATH_ENTRY_MAX_CHARS, SESSION_TURN_BUDGET
from app.core.database import Database
from app.core.exceptions import NotFoundError, StepTimeoutError, ValidationError
from app.models.db import ConversationMessage, QuizSession
from app.models.schemas.session_schema import PublicQuestion, SessionSummary, SessionView
from app.models.schemas.tutor_schema import TranscriptEntry
from app.repositories.session_repository import SessionRepository
from app.services.learner_service import LearnerService
from app.services.tracing import langgraph_callbacks, trace_turn

_PATH_KINDS = {"plan", "lesson", "diagnosis"}


class TutoringService:
    def __init__(self, database: Database, graph: CompiledStateGraph, learners: LearnerService):
        self._database = database
        self._graph = graph
        self._learners = learners
        self._locks: defaultdict[str, threading.Lock] = defaultdict(threading.Lock)

    def start_session(self, student_id: int, turn_budget: int | None = None) -> SessionView:
        student = self._learners.get_student(student_id)
        session_id = str(uuid.uuid4())
        with self._database.session() as session:
            SessionRepository(session).add(QuizSession(id=session_id, student_id=student_id, path=[]))
        greeting = f"Welcome, {student.name}! Let's pick up where your learning stands."
        initial: dict[str, Any] = {
            "student_id": student_id,
            "session_id": session_id,
            "turn": 0,
            "turn_budget": turn_budget or SESSION_TURN_BUDGET,
            "focus_stack": [],
            "transcript": [{"role": "tutor", "kind": "plan", "content": greeting, "details": {}}],
        }
        return self._advance(session_id, student_id, initial, "session.start")

    def submit_answer(self, session_id: str, student_id: int, question_id: int, selected_index: int) -> SessionView:
        view = self.get_session(session_id, student_id)
        if view.pending_question is None or view.pending_question.id != question_id:
            raise ValidationError("That question is not waiting for an answer")
        resume = {"type": "answer", "question_id": question_id, "selected_index": selected_index}
        return self._advance(session_id, student_id, Command(resume=resume), "session.answer")

    def send_message(self, session_id: str, student_id: int, text: str) -> SessionView:
        self._require_open(session_id, student_id)
        return self._advance(session_id, student_id, Command(resume={"type": "message", "text": text}), "session.chat")

    def end_session(self, session_id: str, student_id: int) -> SessionView:
        self._require_open(session_id, student_id)
        return self._advance(session_id, student_id, Command(resume={"type": "end"}), "session.end")

    def get_session(self, session_id: str, student_id: int) -> SessionView:
        self._require_owner(session_id, student_id)
        snapshot = self._graph.get_state(_config(session_id))
        return _to_view(session_id, student_id, snapshot.values)

    def list_sessions(self, student_id: int) -> list[SessionSummary]:
        with self._database.session() as session:
            return [
                SessionSummary(
                    session_id=row.id,
                    is_finished=row.is_finished,
                    turn_count=row.turn_count,
                    started_at=row.started_at,
                    updated_at=row.updated_at,
                )
                for row in SessionRepository(session).list_for_student(student_id)
            ]

    def history(self, session_id: str, student_id: int) -> list[TranscriptEntry]:
        """The stored transcript: available even after the checkpoint is gone."""
        self._require_owner(session_id, student_id)
        with self._database.session() as session:
            return [
                TranscriptEntry(role=m.role, kind=m.kind, content=m.content, details=m.details)
                for m in SessionRepository(session).messages(session_id)
            ]

    def _advance(self, session_id: str, student_id: int, graph_input: Any, trace_name: str) -> SessionView:
        config = _config(session_id)
        with self._locks[session_id]:
            before = len(self._graph.get_state(config).values.get("transcript", []))
            with trace_turn(
                trace_name, session_id, student_id, {"input": str(graph_input)[:TRACE_INPUT_PREVIEW_CHARS]}
            ):
                try:
                    self._graph.invoke(graph_input, config)
                except TimeoutError as error:  # the checkpoint only advances on success: safe to retry
                    raise StepTimeoutError("The tutor took too long to respond. Please try again.") from error
            values = self._graph.get_state(config).values
            self._record(session_id, student_id, values, values.get("transcript", [])[before:])
        return _to_view(session_id, student_id, values)

    def _record(self, session_id: str, student_id: int, values: dict[str, Any], new_entries: list[dict[str, Any]]):
        with self._database.session() as session:
            repository = SessionRepository(session)
            repository.add_messages(
                [
                    ConversationMessage(
                        session_id=session_id,
                        student_id=student_id,
                        role=entry["role"],
                        kind=entry["kind"],
                        content=entry["content"],
                        details=entry.get("details", {}),
                    )
                    for entry in new_entries
                ]
            )
            row = repository.get(session_id)
            if row is None:
                return
            row.turn_count = values.get("turn", 0)
            row.is_finished = bool(values.get("is_finished"))
            row.path = [
                *row.path,
                *(
                    {"kind": e["kind"], "content": e["content"][:PATH_ENTRY_MAX_CHARS], **_path_details(e)}
                    for e in new_entries
                    if e["kind"] in _PATH_KINDS
                ),
            ]

    def _require_owner(self, session_id: str, student_id: int) -> None:
        with self._database.session() as session:
            row = SessionRepository(session).get(session_id)
        if row is None or row.student_id != student_id:
            raise NotFoundError("Session not found")

    def _require_open(self, session_id: str, student_id: int) -> None:
        if self.get_session(session_id, student_id).is_finished:
            raise ValidationError("This session has ended")


def _config(session_id: str) -> RunnableConfig:
    return {
        "configurable": {"thread_id": session_id},
        "recursion_limit": GRAPH_RECURSION_LIMIT,
        "callbacks": langgraph_callbacks(),
    }


def _path_details(entry: dict[str, Any]) -> dict[str, Any]:
    details = entry.get("details", {})
    keys = ("concept_id", "concept_name", "origin_concept_id", "root_gap_concept_id", "is_reteach")
    return {key: details[key] for key in keys if key in details}


def _to_view(session_id: str, student_id: int, values: dict[str, Any]) -> SessionView:
    question = values.get("current_question")
    is_finished = bool(values.get("is_finished"))
    focus = values.get("focus_stack") or []
    return SessionView(
        session_id=session_id,
        student_id=student_id,
        is_finished=is_finished,
        turn=values.get("turn", 0),
        turn_budget=values.get("turn_budget", 0),
        focus_concept_id=focus[-1] if focus else None,
        pending_question=(
            None
            if question is None or is_finished
            else PublicQuestion(
                id=question["id"],
                concept_id=question["concept_id"],
                stem=question["stem"],
                options=[option["text"] for option in question["options"]],
                difficulty=question["difficulty"],
            )
        ),
        root_gap_concept_ids=list(values.get("root_gap_ids", [])),
        transcript=[TranscriptEntry.model_validate(entry) for entry in values.get("transcript", [])],
    )
