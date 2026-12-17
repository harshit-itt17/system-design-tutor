from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.constants.curriculum import (
    MAX_QUESTIONS_PER_ADMIN_REQUEST,
    QUESTIONS_PER_GENERATION,
    CurriculumStatus,
    QuestionStatus,
)
from app.models.schemas.tutor_schema import ConceptRecord, GraphEdge, QuestionView


class QuestionRecord(BaseModel):
    question: QuestionView
    origin: str
    status: str
    review_note: str | None


class CurriculumGraph(BaseModel):
    concepts: list[ConceptRecord]
    edges: list[GraphEdge]


class CurriculumStatusRequest(BaseModel):
    status: CurriculumStatus


class QuestionStatusRequest(BaseModel):
    status: QuestionStatus


class GenerateQuestionsRequest(BaseModel):
    count: int = Field(default=QUESTIONS_PER_GENERATION, ge=1, le=MAX_QUESTIONS_PER_ADMIN_REQUEST)


class BookView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    file_name: str
    status: str
    rejection_reason: str | None
    passage_count: int
    uploaded_at: datetime


class LibraryView(BaseModel):
    books: list[BookView]
    max_books: int
    free_slots: int
    max_upload_mb: int
    title_max_chars: int
    min_topics_covered: int
    pending_embeddings: int
