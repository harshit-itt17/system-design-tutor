"""Typed contracts passed between agents, services and the graph state (JSON-serialisable)."""

from pydantic import BaseModel, Field, field_validator, model_validator

from app.constants.curriculum import Difficulty
from app.constants.tutoring import OPTIONS_PER_QUESTION


class ConceptView(BaseModel):
    id: int
    key: str
    name: str
    description: str
    level: int
    keywords: list[str] = Field(default_factory=list)
    """Terms the books use for this topic: the keyword half of a topic search."""


class Passage(BaseModel):
    """A retrieved source passage."""

    chunk_id: int
    source: str
    """The title of the book it comes from."""
    section: str
    url: str | None = None
    text: str
    score: float = 0.0

    @property
    def citation(self) -> str:
        return f"{self.source} · {self.section}"


class QuestionOption(BaseModel):
    text: str
    misconception: str | None = None
    """What picking this (wrong) option suggests the learner believes."""
    signals_concept_key: str | None = None
    """A prerequisite this wrong option points to, used by the Diagnoser."""


class QuestionView(BaseModel):
    id: int
    concept_id: int
    stem: str
    options: list[QuestionOption]
    correct_index: int
    explanation: str
    difficulty: Difficulty
    citation: str | None = None


class GradeResult(BaseModel):
    question_id: int
    concept_id: int
    selected_index: int
    is_correct: bool
    correct_index: int
    explanation: str
    misconception: str | None = None
    signals_concept_key: str | None = None
    mastery_after: float


class MasteryView(BaseModel):
    concept_id: int
    concept_key: str
    concept_name: str
    level: int
    probability: float
    attempts: int
    is_mastered: bool


class TranscriptEntry(BaseModel):
    role: str
    kind: str
    content: str
    details: dict[str, object] = Field(default_factory=dict)


class ConceptRecord(ConceptView):
    origin: str
    status: str
    citation: str | None
    review_note: str | None


class GraphEdge(BaseModel):
    id: int
    concept_key: str
    prerequisite_key: str
    origin: str
    status: str
    rationale: str | None
    citation: str | None
    review_note: str | None


class QuestionDraft(BaseModel):
    """A question as the Quizzer generates it. Stored as pending until an admin approves it."""

    stem: str = Field(min_length=15, max_length=600)
    options: list[QuestionOption] = Field(min_length=OPTIONS_PER_QUESTION, max_length=OPTIONS_PER_QUESTION)
    correct_index: int = Field(ge=0, lt=OPTIONS_PER_QUESTION)
    explanation: str = Field(min_length=10, max_length=1200)
    difficulty: Difficulty
    evidence_chunk_id: int
    """The retrieved passage that supports the correct answer."""

    @field_validator("options")
    @classmethod
    def options_must_differ(cls, options: list[QuestionOption]) -> list[QuestionOption]:
        if len({option.text.strip().lower() for option in options}) != len(options):
            raise ValueError("options must be distinct")
        return options

    @model_validator(mode="after")
    def wrong_options_name_a_misconception(self) -> "QuestionDraft":
        for index, option in enumerate(self.options):
            if index != self.correct_index and not (option.misconception or "").strip():
                raise ValueError("every wrong option must name the misconception it reveals")
        return self
