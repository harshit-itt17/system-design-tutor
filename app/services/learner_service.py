"""Learner profiles, grading, attempts and mastery (tools: get_mastery, grade_answer, log_attempt, update_mastery)."""

from app.constants.auth import Role
from app.constants.tutoring import MASTERY_THRESHOLD, TeachingStyle
from app.core.database import Database
from app.core.exceptions import NotFoundError, ValidationError
from app.models.db import Attempt, Mastery, Student
from app.models.schemas.tutor_schema import GradeResult, MasteryView, QuestionView
from app.repositories.concept_repository import ConceptRepository
from app.repositories.learner_repository import LearnerRepository
from app.services.mastery_model import MasteryModel
from app.utils.security import hash_password


class LearnerService:
    def __init__(self, database: Database, mastery_model: MasteryModel) -> None:
        self._database = database
        self._mastery_model = mastery_model

    # --- profiles ---

    def create_student(
        self,
        name: str,
        teaching_style: TeachingStyle = TeachingStyle.EXAMPLE_FIRST,
        username: str | None = None,
        password: str | None = None,
        role: Role = Role.LEARNER,
    ) -> Student:
        with self._database.session() as session:
            repository = LearnerRepository(session)
            if username and repository.get_by_username(username):
                raise ValidationError("That username is taken")
            student = Student(
                name=name,
                teaching_style=teaching_style,
                username=username,
                password_hash=hash_password(password) if password else None,
                role=role,
            )
            return repository.add(student)

    def get_student(self, student_id: int) -> Student:
        with self._database.session() as session:
            student = LearnerRepository(session).get(student_id)
        if student is None:
            raise NotFoundError("Learner not found")
        return student

    def find_by_username(self, username: str) -> Student | None:
        with self._database.session() as session:
            return LearnerRepository(session).get_by_username(username)

    def list_students(self) -> list[Student]:
        with self._database.session() as session:
            return list(LearnerRepository(session).list_students())

    def update_teaching_style(self, student_id: int, teaching_style: TeachingStyle) -> Student:
        with self._database.session() as session:
            student = LearnerRepository(session).get(student_id)
            if student is None:
                raise NotFoundError("Learner not found")
            student.teaching_style = teaching_style
            return student

    # --- mastery ---

    def get_mastery(self, student_id: int) -> list[MasteryView]:
        """Mastery for every active concept; concepts never practised show the prior."""
        threshold = MASTERY_THRESHOLD
        with self._database.session() as session:
            records = LearnerRepository(session).mastery(student_id)
            concepts = ConceptRepository(session).list_concepts()
            views = []
            for concept in concepts:
                record = records.get(concept.id)
                probability = record.probability if record else self._mastery_model.prior
                views.append(
                    MasteryView(
                        concept_id=concept.id,
                        concept_key=concept.key,
                        concept_name=concept.name,
                        level=concept.level,
                        probability=round(probability, 3),
                        attempts=record.attempts_count if record else 0,
                        is_mastered=probability >= threshold,
                    )
                )
        return views

    def mastery_by_concept(self, student_id: int) -> dict[int, float]:
        return {view.concept_id: view.probability for view in self.get_mastery(student_id)}

    # --- answering ---

    def grade_and_record(
        self, student_id: int, question: QuestionView, selected_index: int, session_id: str | None
    ) -> GradeResult:
        """grade_answer + log_attempt + update_mastery, in one transaction."""
        if not 0 <= selected_index < len(question.options):
            raise ValidationError("That option does not exist")
        is_correct = selected_index == question.correct_index
        chosen = question.options[selected_index]
        with self._database.session() as session:
            repository = LearnerRepository(session)
            repository.add_attempt(
                Attempt(
                    student_id=student_id,
                    question_id=question.id,
                    session_id=session_id,
                    selected_index=selected_index,
                    is_correct=is_correct,
                )
            )
            record = repository.get_mastery(student_id, question.concept_id)
            before = record.probability if record else self._mastery_model.prior
            after = self._mastery_model.update(before, is_correct)
            repository.save_mastery(
                Mastery(
                    student_id=student_id,
                    concept_id=question.concept_id,
                    probability=after,
                    attempts_count=(record.attempts_count if record else 0) + 1,
                )
            )
        return GradeResult(
            question_id=question.id,
            concept_id=question.concept_id,
            selected_index=selected_index,
            is_correct=is_correct,
            correct_index=question.correct_index,
            explanation=question.explanation,
            misconception=None if is_correct else chosen.misconception,
            signals_concept_key=None if is_correct else chosen.signals_concept_key,
            mastery_after=round(after, 3),
        )
