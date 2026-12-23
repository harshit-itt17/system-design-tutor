"""Orchestrator: owns the session flow. It waits for the learner (a LangGraph interrupt) and
routes between the agents; it calls no tools itself."""

from typing import Any

from langgraph.types import interrupt

from app.agents.base_agent import tutor_message
from app.constants.tutoring import MessageKind, PlannerAction
from app.models.state.tutor_state import TutorState

# Node names, shared by the routes below and the graph builder.
PLANNER = "planner"
CONTENT = "content"
QUIZZER = "quizzer"
AWAIT_LEARNER = "await_learner"
GRADE = "grade"
CHAT = "chat"
DIAGNOSER = "diagnoser"
WRAP_UP = "wrap_up"


class Orchestrator:
    def await_learner(self, state: TutorState) -> dict[str, Any]:
        """Pause until the learner answers the pending question, chats, or ends the session.

        The interrupt payload is what the API shows; the resume value is the learner's input.
        """
        learner_input = interrupt({"question": _public_question(state.get("current_question"))})
        return {"learner_input": learner_input}

    def wrap_up(self, state: TutorState) -> dict[str, Any]:  # noqa: ARG002 - LangGraph nodes take the state
        message = tutor_message(MessageKind.PLAN, "Session ended. Your answers and mastery are saved.")
        return {"is_finished": True, "current_question": None, "transcript": [message]}

    @staticmethod
    def route_after_planner(state: TutorState) -> str:
        action = state.get("next_action")
        if action == PlannerAction.FINISH:
            return WRAP_UP
        return CONTENT if action == PlannerAction.TEACH else QUIZZER

    @staticmethod
    def route_after_quizzer(state: TutorState) -> str:
        return AWAIT_LEARNER if state.get("current_question") else PLANNER

    @staticmethod
    def route_learner_input(state: TutorState) -> str:
        learner_input = state.get("learner_input") or {}
        kind = learner_input.get("type")
        if kind == "answer":
            return GRADE
        if kind == "message":
            return CHAT
        return WRAP_UP

    @staticmethod
    def route_after_grade(state: TutorState) -> str:
        grade = state.get("last_grade") or {}
        if state.get("is_probe") or not grade.get("is_correct"):
            return DIAGNOSER
        return PLANNER

    @staticmethod
    def route_after_diagnoser(state: TutorState) -> str:
        return QUIZZER if state.get("is_probe") else PLANNER


def _public_question(question: dict[str, Any] | None) -> dict[str, Any] | None:
    """The question without its answer key."""
    if question is None:
        return None
    return {
        "id": question["id"],
        "concept_id": question["concept_id"],
        "stem": question["stem"],
        "options": [option["text"] for option in question["options"]],
        "difficulty": question["difficulty"],
    }
