"""LangGraph state for one tutoring session. The checkpointer persists it after every step."""

import operator
from typing import Annotated, Any, TypedDict

from pydantic import BaseModel, Field


class Diagnosis(BaseModel):
    """The Diagnoser's walk down the prerequisite graph after a wrong answer."""

    origin_concept_id: int
    focus_concept_id: int
    """The concept whose prerequisites are being checked right now."""
    probing_concept_id: int | None = None
    cleared_concept_ids: list[int] = Field(default_factory=list)
    """Prerequisites the learner answered correctly while probing."""
    hint_concept_key: str | None = None
    """A prerequisite the learner's wrong option pointed to: probed first."""


class TutorState(TypedDict, total=False):
    student_id: int
    session_id: str
    turn: int
    turn_budget: int

    # Planner
    focus_stack: list[int]
    """Concepts being worked on; a root gap found by the Diagnoser is pushed on top."""
    next_action: str
    lesson_counts: dict[str, int]
    """Lessons given per concept id (str keys: JSON-safe) in this session."""
    wrong_streak: int
    question_counts: dict[str, int]
    """Questions asked per concept id in this session."""
    wrong_counts: dict[str, int]

    # Quizzer
    quiz_concept_id: int | None
    current_question: dict[str, Any] | None
    asked_question_ids: list[int]
    last_grade: dict[str, Any] | None
    is_probe: bool

    # Diagnoser
    diagnosis: dict[str, Any] | None
    root_gap_ids: Annotated[list[int], operator.add]

    # Conversation: short-term memory. `transcript` grows with every turn.
    transcript: Annotated[list[dict[str, Any]], operator.add]
    learner_input: dict[str, Any] | None
    is_finished: bool
