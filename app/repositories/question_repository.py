from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants.curriculum import QuestionStatus
from app.models.db import Attempt, Question


class QuestionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, question_id: int) -> Question | None:
        return self._session.get(Question, question_id)

    def add(self, question: Question) -> Question:
        self._session.add(question)
        self._session.flush()
        return question

    def list_questions(
        self,
        concept_id: int | None = None,
        status: QuestionStatus | None = QuestionStatus.APPROVED,
    ) -> Sequence[Question]:
        query = select(Question).order_by(Question.concept_id, Question.id)
        if concept_id is not None:
            query = query.where(Question.concept_id == concept_id)
        if status is not None:
            query = query.where(Question.status == status)
        return self._session.scalars(query).all()

    def count(self, concept_id: int, status: QuestionStatus, exclude_ids: Sequence[int] = ()) -> int:
        query = select(func.count()).where(Question.concept_id == concept_id, Question.status == status)
        if exclude_ids:
            query = query.where(Question.id.not_in(exclude_ids))
        return int(self._session.scalar(query) or 0)

    def least_seen_for_student(
        self, concept_id: int, student_id: int, exclude_ids: Sequence[int], limit: int
    ) -> Sequence[tuple[Question, int]]:
        """Approved questions, fewest past attempts by this student first."""
        seen = (
            select(Attempt.question_id, func.count().label("times_seen"))
            .where(Attempt.student_id == student_id)
            .group_by(Attempt.question_id)
            .subquery()
        )
        times_seen = func.coalesce(seen.c.times_seen, 0)
        query = (
            select(Question, times_seen)
            .outerjoin(seen, seen.c.question_id == Question.id)
            .where(
                Question.concept_id == concept_id,
                Question.status == QuestionStatus.APPROVED,
                Question.id.not_in(exclude_ids) if exclude_ids else Question.id.is_not(None),
            )
            .order_by(times_seen, func.random())
            .limit(limit)
        )
        return [(row[0], int(row[1])) for row in self._session.execute(query).all()]
