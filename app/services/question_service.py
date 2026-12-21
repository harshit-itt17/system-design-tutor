"""The question bank (tool: fetch_questions), generated questions waiting for review, and admin review."""

from collections.abc import Sequence

from app.constants.curriculum import Difficulty, Origin, QuestionStatus
from app.core.database import Database
from app.core.exceptions import NotFoundError, ValidationError
from app.ingestion.book_inspection import normalise_text
from app.models.db import Question
from app.models.schemas.tutor_schema import QuestionDraft, QuestionOption, QuestionView
from app.repositories.question_repository import QuestionRepository


class QuestionService:
    def __init__(self, database: Database) -> None:
        self._database = database

    def fetch_question(
        self, concept_id: int, student_id: int, exclude_ids: Sequence[int] = ()
    ) -> tuple[QuestionView, int] | None:
        """The approved question this learner has seen least (with how often they saw it)."""
        with self._database.session() as session:
            rows = QuestionRepository(session).least_seen_for_student(concept_id, student_id, exclude_ids, limit=1)
            return (to_view(rows[0][0]), rows[0][1]) if rows else None

    def get_question(self, question_id: int) -> QuestionView:
        with self._database.session() as session:
            question = QuestionRepository(session).get(question_id)
        if question is None:
            raise ValidationError("Question not found")
        return to_view(question)

    def list_questions(
        self, concept_id: int | None = None, status: QuestionStatus | None = QuestionStatus.APPROVED
    ) -> list[QuestionView]:
        with self._database.session() as session:
            return [to_view(q) for q in QuestionRepository(session).list_questions(concept_id, status)]

    def list_with_status(self, status: QuestionStatus | None = None) -> list[tuple[QuestionView, str, str, str | None]]:
        """(question, origin, status, review note) for the admin review page."""
        with self._database.session() as session:
            return [
                (to_view(q), q.origin, q.status, q.review_note)
                for q in QuestionRepository(session).list_questions(status=status)
            ]

    def approved_left(self, concept_id: int, exclude_ids: Sequence[int] = ()) -> int:
        """Approved questions on the topic not among `exclude_ids` (e.g. already asked this session)."""
        with self._database.session() as session:
            return QuestionRepository(session).count(concept_id, QuestionStatus.APPROVED, exclude_ids)

    def pending_count(self, concept_id: int) -> int:
        with self._database.session() as session:
            return QuestionRepository(session).count(concept_id, QuestionStatus.PENDING)

    def add_generated(self, concept_id: int, draft: QuestionDraft, citation: str) -> QuestionView | None:
        """Store a generated question as pending review. None if the topic already has the same question."""
        stem = draft.stem.strip()
        with self._database.session() as session:
            repository = QuestionRepository(session)
            existing = {normalise_text(q.stem) for q in repository.list_questions(concept_id, status=None)}
            if normalise_text(stem) in existing:
                return None
            question = repository.add(
                Question(
                    concept_id=concept_id,
                    stem=stem,
                    options=[option.model_dump() for option in draft.options],
                    correct_index=draft.correct_index,
                    explanation=draft.explanation,
                    difficulty=draft.difficulty,
                    origin=Origin.GENERATED,
                    status=QuestionStatus.PENDING,
                    citation=citation,
                )
            )
            return to_view(question)

    def set_status(self, question_id: int, status: QuestionStatus) -> None:
        with self._database.session() as session:
            question = QuestionRepository(session).get(question_id)
            if question is None:
                raise NotFoundError("Question not found")
            question.status = status


def to_view(question: Question) -> QuestionView:
    return QuestionView(
        id=question.id,
        concept_id=question.concept_id,
        stem=question.stem,
        options=[QuestionOption.model_validate(option) for option in question.options],
        correct_index=question.correct_index,
        explanation=question.explanation,
        difficulty=Difficulty(question.difficulty),
        citation=question.citation,
    )
