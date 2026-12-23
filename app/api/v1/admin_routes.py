"""Admin: review the curriculum and generated questions, and manage the book library."""

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status

from app.api.deps import AdminDep, ContainerDep
from app.constants.content import (
    BOOK_TITLE_MAX_CHARS,
    BOOK_TITLE_MIN_CHARS,
    MAX_BOOK_UPLOAD_MB,
    MAX_BOOKS,
    MIN_TOPICS_COVERED,
)
from app.models.schemas.admin_schema import (
    BookView,
    CurriculumGraph,
    CurriculumStatusRequest,
    GenerateQuestionsRequest,
    LibraryView,
    QuestionRecord,
    QuestionStatusRequest,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/curriculum")
def full_curriculum(container: ContainerDep, _: AdminDep) -> CurriculumGraph:
    """Every topic and prerequisite link, active or retired."""
    return CurriculumGraph(
        concepts=container.curriculum.list_concept_records(status=None),
        edges=container.curriculum.list_edges(status=None),
    )


@router.post("/edges/{edge_id}/status", status_code=status.HTTP_204_NO_CONTENT)
def set_edge_status(edge_id: int, request: CurriculumStatusRequest, container: ContainerDep, _: AdminDep) -> None:
    container.curriculum.set_edge_status(edge_id, request.status)


@router.post("/concepts/{concept_id}/status", status_code=status.HTTP_204_NO_CONTENT)
def set_concept_status(concept_id: int, request: CurriculumStatusRequest, container: ContainerDep, _: AdminDep) -> None:
    container.curriculum.set_concept_status(concept_id, request.status)


@router.get("/questions")
def all_questions(container: ContainerDep, _: AdminDep) -> list[QuestionRecord]:
    """Every question with its topic, difficulty, origin and status (pending generated ones included)."""
    return [
        QuestionRecord(question=question, origin=origin, status=state, review_note=note)
        for question, origin, state, note in container.questions.list_with_status()
    ]


@router.post("/questions/{question_id}/status", status_code=status.HTTP_204_NO_CONTENT)
def set_question_status(question_id: int, request: QuestionStatusRequest, container: ContainerDep, _: AdminDep) -> None:
    """Approve a pending question so it can be asked, or reject one (pending or approved) so it never is."""
    container.questions.set_status(question_id, request.status)


@router.post("/concepts/{concept_id}/generated-questions", status_code=status.HTTP_202_ACCEPTED)
def generate_questions(
    concept_id: int, request: GenerateQuestionsRequest, container: ContainerDep, _: AdminDep
) -> dict[str, bool]:
    """Have the Quizzer write questions for a topic in the background; they appear as pending for review."""
    container.curriculum.get_concept(concept_id)  # 404 for an unknown topic
    return {"queued": container.agents.quizzer.request_questions(concept_id, request.count)}


@router.get("/library")
def library(container: ContainerDep, _: AdminDep) -> LibraryView:
    return LibraryView(
        books=container.library.list_books(),
        max_books=MAX_BOOKS,
        free_slots=container.library.free_slots(),
        max_upload_mb=MAX_BOOK_UPLOAD_MB,
        title_max_chars=BOOK_TITLE_MAX_CHARS,
        min_topics_covered=MIN_TOPICS_COVERED,
        pending_embeddings=container.content.pending_embeddings(),
    )


@router.post("/books", status_code=status.HTTP_202_ACCEPTED)
def upload_book(
    container: ContainerDep,
    admin: AdminDep,
    file: Annotated[UploadFile, File(description="PDF, Markdown or text")],
    title: Annotated[
        str,
        Form(min_length=BOOK_TITLE_MIN_CHARS, max_length=BOOK_TITLE_MAX_CHARS, description="The book's title"),
    ],
) -> BookView:
    """Check and queue a book. It is read, validated and embedded in the background: watch its status in /library.

    409 for a full library or a duplicate title or file; 422 for a wrong type, an empty file or one too large.
    """
    return container.library.submit_upload(file.filename or "", file.file, title, admin.student_id)


@router.delete("/books/{book_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_book(book_id: int, container: ContainerDep, _: AdminDep) -> None:
    container.library.remove(book_id)
