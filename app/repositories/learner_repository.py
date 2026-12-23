"""Students, their attempts and their mastery."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.db import Attempt, Mastery, Student


class LearnerRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, student_id: int) -> Student | None:
        return self._session.get(Student, student_id)

    def get_by_username(self, username: str) -> Student | None:
        return self._session.scalar(select(Student).where(Student.username == username))

    def list_students(self) -> Sequence[Student]:
        return self._session.scalars(select(Student).order_by(Student.name)).all()

    def add(self, student: Student) -> Student:
        self._session.add(student)
        self._session.flush()
        return student

    def mastery(self, student_id: int) -> dict[int, Mastery]:
        rows = self._session.scalars(select(Mastery).where(Mastery.student_id == student_id))
        return {row.concept_id: row for row in rows}

    def get_mastery(self, student_id: int, concept_id: int) -> Mastery | None:
        return self._session.get(Mastery, (student_id, concept_id))

    def save_mastery(self, mastery: Mastery) -> None:
        self._session.merge(mastery)

    def add_attempt(self, attempt: Attempt) -> Attempt:
        self._session.add(attempt)
        self._session.flush()
        return attempt

    def attempts(self, student_id: int) -> Sequence[Attempt]:
        return self._session.scalars(select(Attempt).where(Attempt.student_id == student_id).order_by(Attempt.id)).all()
