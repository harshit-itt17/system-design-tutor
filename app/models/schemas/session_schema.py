from datetime import datetime

from pydantic import BaseModel, Field

from app.constants.curriculum import Difficulty
from app.constants.tutoring import MAX_TURN_BUDGET, MIN_TURN_BUDGET, OPTIONS_PER_QUESTION
from app.models.schemas.tutor_schema import TranscriptEntry


class PublicQuestion(BaseModel):
    """A question as the learner sees it: no answer key."""

    id: int
    concept_id: int
    stem: str
    options: list[str]
    difficulty: Difficulty


class SessionView(BaseModel):
    session_id: str
    student_id: int
    is_finished: bool
    turn: int
    turn_budget: int
    focus_concept_id: int | None
    pending_question: PublicQuestion | None
    root_gap_concept_ids: list[int]
    """Root gaps the Diagnoser found this session (a concept can appear more than once)."""
    transcript: list[TranscriptEntry]


class SessionSummary(BaseModel):
    session_id: str
    is_finished: bool
    turn_count: int
    started_at: datetime
    updated_at: datetime


class StartSessionRequest(BaseModel):
    turn_budget: int | None = Field(default=None, ge=MIN_TURN_BUDGET, le=MAX_TURN_BUDGET)


class AnswerRequest(BaseModel):
    question_id: int
    selected_index: int = Field(ge=0, lt=OPTIONS_PER_QUESTION)


class ChatRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
