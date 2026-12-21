"""The book library: at most MAX_BOOKS validated books, each processed by a background job.

An upload is answered quickly: the cheap checks (type, size, empty file, free slot, duplicate title or file) run in
the request, the file is saved, and a QUEUED book row is returned. The book's row is the job: a background worker
reads the file, runs the checks that need its text (title inside the file, passage overlap with loaded books,
curriculum coverage), then stores and embeds the passages and marks the book READY, or marks it REJECTED with the
reason. Search only uses READY books, so nothing half-processed is ever cited. Jobs that a restart interrupted are
re-queued at start-up from their status.
"""

import hashlib
import uuid
from pathlib import Path
from typing import BinaryIO

from sqlalchemy.exc import IntegrityError

from app.constants.content import (
    FILE_NAME_MAX_CHARS,
    MAX_BOOK_UPLOAD_MB,
    MAX_BOOKS,
    MIN_TOPICS_COVERED,
    PASSAGE_OVERLAP_LIMIT,
    UPLOAD_READ_CHUNK_BYTES,
    BookStatus,
)
from app.core.background import TaskQueue
from app.core.database import Database
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.ingestion.book_inspection import (
    covered_topics,
    normalise_text,
    passage_hash,
    title_found_in_file,
    title_matches,
)
from app.ingestion.book_loader import SUPPORTED_SUFFIXES, BookText, read_book
from app.models.db import Book, ContentChunk
from app.models.schemas.admin_schema import BookView
from app.repositories.book_repository import BookRepository
from app.repositories.content_repository import ContentRepository
from app.services.content_service import ContentService
from app.services.curriculum_service import CurriculumService
from app.utils.logger import get_logger

logger = get_logger(__name__)

_MAX_UPLOAD_BYTES = MAX_BOOK_UPLOAD_MB * 1024 * 1024
_FULL_LIBRARY = f"The library already has {MAX_BOOKS} books; remove one first"


class LibraryService:
    def __init__(
        self,
        database: Database,
        content: ContentService,
        curriculum: CurriculumService,
        books_dir: Path,
        queue: TaskQueue,
    ) -> None:
        self._database = database
        self._content = content
        self._curriculum = curriculum
        self._books_dir = books_dir
        self._queue = queue

    # --- reads ---

    def list_books(self) -> list[BookView]:
        with self._database.session() as session:
            return [BookView.model_validate(book) for book in BookRepository(session).list_books()]

    def free_slots(self) -> int:
        with self._database.session() as session:
            return max(MAX_BOOKS - BookRepository(session).count_in_library(), 0)

    # --- upload ---

    def submit_upload(self, file_name: str, upload_stream: BinaryIO, title: str, uploaded_by: int | None) -> BookView:
        """Run the cheap checks, save the file and queue the book. Raises ValidationError or ConflictError."""
        suffix = Path(file_name).suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            raise ValidationError(f"Unsupported file type; use one of {', '.join(sorted(SUPPORTED_SUFFIXES))}")
        normalised = normalise_text(title)
        if not normalised:
            raise ValidationError("The title needs at least one letter or digit")
        self._check_room_and_title(normalised)

        path = self._books_dir / f"{uuid.uuid4().hex}{suffix}"  # never trust the client's file name
        content_hash = _save_upload(upload_stream, path)
        try:
            book = self._add_queued_book(title.strip(), normalised, file_name, path, content_hash, uploaded_by)
        except (ConflictError, ValidationError):
            path.unlink(missing_ok=True)
            raise
        self._queue.submit(f"book:{book.id}", lambda: self.ingest_book(book.id))
        return book

    def _check_room_and_title(self, normalised_title: str) -> None:
        with self._database.session() as session:
            books = BookRepository(session)
            if books.count_in_library() >= MAX_BOOKS:
                raise ConflictError(_FULL_LIBRARY)
            if books.find_live(normalised_title=normalised_title):
                raise ConflictError("A book with this title is already in the library")

    def _add_queued_book(
        self, title: str, normalised: str, file_name: str, path: Path, content_hash: str, uploaded_by: int | None
    ) -> BookView:
        try:
            with self._database.session() as session:
                books = BookRepository(session)
                if books.find_live(content_hash=content_hash):
                    raise ConflictError("This file is already in the library (same content)")
                if books.count_in_library() >= MAX_BOOKS:  # another upload took the last slot meanwhile
                    raise ConflictError(_FULL_LIBRARY)
                book = books.add(
                    Book(
                        title=title,
                        normalised_title=normalised,
                        file_name=Path(file_name).name[:FILE_NAME_MAX_CHARS],
                        stored_path=str(path),
                        content_hash=content_hash,
                        status=BookStatus.QUEUED,
                        uploaded_by=uploaded_by,
                    )
                )
                return BookView.model_validate(book)
        except IntegrityError as error:  # the unique indexes caught a duplicate uploaded at the same moment
            raise ConflictError("A book with this title or content is already in the library") from error

    # --- the background job ---

    def ingest_book(self, book_id: int) -> None:
        """Validate the book and store its passages, then embed them.
        A problem with the file rejects the book. A failed embedding (a provider outage) does not: the stored
        passages stay, the book stays unfinished, and `resume_unfinished` finishes it at the next start-up."""
        path, title = self._start_processing(book_id)
        if not self._has_passages(book_id) and not self._validate_and_store(book_id, path, title):
            return
        path.unlink(missing_ok=True)
        try:
            self._content.embed_pending()
        except Exception:  # noqa: BLE001 - an embedding outage must not reject a valid book, nor stop the worker
            logger.exception("Embedding book %d failed; it will be retried at the next start-up", book_id)
            return
        self._mark_ready(book_id)

    def _validate_and_store(self, book_id: int, path: Path, title: str) -> bool:
        """True when the passages are stored; otherwise the book is rejected."""
        try:
            book_text = read_book(path)
            reason = self._rejection_reason(title, book_text)
            if reason:
                self._reject(book_id, reason)
                return False
            self._store_passages(book_id, book_text)
            return True
        except Exception:  # noqa: BLE001 - a broken file rejects the book, never the worker
            logger.exception("Reading book %d failed", book_id)
            self._reject(book_id, "The file could not be processed; check that it opens, then upload it again")
            return False
        finally:
            path.unlink(missing_ok=True)

    def _has_passages(self, book_id: int) -> bool:
        """Passages are stored in one transaction, so any passage means an earlier run stored all of them."""
        with self._database.session() as session:
            return ContentRepository(session).count_for_book(book_id) > 0

    def resume_unfinished(self) -> int:
        """Re-queue books whose job a restart interrupted. Returns how many."""
        with self._database.session() as session:
            unfinished = BookRepository(session).unfinished()
            for book in unfinished:
                book.status = BookStatus.QUEUED
            book_ids = [book.id for book in unfinished]
        for book_id in book_ids:
            self._queue.submit(f"book:{book_id}", lambda book_id=book_id: self.ingest_book(book_id))  # type: ignore[misc]
        return len(book_ids)

    def _start_processing(self, book_id: int) -> tuple[Path, str]:
        with self._database.session() as session:
            book = BookRepository(session).get(book_id)
            if book is None:
                raise NotFoundError("Book not found")
            book.status = BookStatus.PROCESSING
            return Path(book.stored_path), book.title

    def _rejection_reason(self, title: str, book_text: BookText) -> str | None:
        if not book_text.passages:
            return "No readable text was found in the file"
        if not title_matches(title, book_text):
            found = title_found_in_file(book_text)
            return f'The title "{title}" was not found in the file; the file\'s own title is "{found}"'
        duplicate = self._largely_same_book(book_text)
        if duplicate:
            return duplicate
        covered = covered_topics((p.text for p in book_text.passages), self._curriculum.coverage_keywords())
        if len(covered) < MIN_TOPICS_COVERED:
            found = ", ".join(covered) or "none"
            return (
                f"Not a system design book: it covers {len(covered)} curriculum topic(s) ({found}); "
                f"at least {MIN_TOPICS_COVERED} are needed"
            )
        return None

    def _largely_same_book(self, book_text: BookText) -> str | None:
        hashes = list({passage_hash(passage.text) for passage in book_text.passages})
        with self._database.session() as session:
            matches = ContentRepository(session).matching_passages_by_book(hashes)
            books = BookRepository(session)
            for other_id, matching in matches.items():
                share = matching / len(hashes)
                if share >= PASSAGE_OVERLAP_LIMIT:
                    other = books.get(other_id)
                    name = other.title if other else "a loaded book"
                    return f'{share:.0%} of its passages match "{name}": it is the same book under another title'
        return None

    def _store_passages(self, book_id: int, book_text: BookText) -> None:
        with self._database.session() as session:
            ContentRepository(session).add_many(
                [
                    ContentChunk(
                        book_id=book_id,
                        section=passage.section,
                        ordinal=passage.ordinal,
                        url=None,
                        text=passage.text,
                        text_hash=passage_hash(passage.text),
                    )
                    for passage in book_text.passages
                ]
            )

    def _mark_ready(self, book_id: int) -> None:
        with self._database.session() as session:
            passage_count = ContentRepository(session).count_for_book(book_id)
            book = BookRepository(session).get(book_id)
            if book is not None:
                book.status = BookStatus.READY
                book.passage_count = passage_count
                book.rejection_reason = None
        logger.info("Book %d is ready: %d passages", book_id, passage_count)

    def _reject(self, book_id: int, reason: str) -> None:
        with self._database.session() as session:
            ContentRepository(session).delete_for_book(book_id)
            book = BookRepository(session).get(book_id)
            if book is not None:
                book.status = BookStatus.REJECTED
                book.rejection_reason = reason
                book.passage_count = 0
        logger.info("Book %d rejected: %s", book_id, reason)

    # --- removal ---

    def remove(self, book_id: int) -> None:
        """Delete a book and its passages. A book still being processed cannot be removed until its job ends."""
        with self._database.session() as session:
            books = BookRepository(session)
            book = books.get(book_id)
            if book is None:
                raise NotFoundError("Book not found")
            if book.status == BookStatus.PROCESSING:
                raise ConflictError("This book is still being processed; try again when it is ready or rejected")
            stored_path = Path(book.stored_path)
            books.delete(book)  # its passages go with it (foreign key ON DELETE CASCADE)
        stored_path.unlink(missing_ok=True)


def _save_upload(upload_stream: BinaryIO, path: Path) -> str:
    """Stream the upload to disk, enforcing the size limit and rejecting an empty file. Returns its SHA-256."""
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    written = 0
    with path.open("wb") as target:
        while chunk := upload_stream.read(UPLOAD_READ_CHUNK_BYTES):
            written += len(chunk)
            if written > _MAX_UPLOAD_BYTES:
                target.close()
                path.unlink(missing_ok=True)
                raise ValidationError(f"File is larger than {MAX_BOOK_UPLOAD_MB} MB")
            digest.update(chunk)
            target.write(chunk)
    if written == 0:
        path.unlink(missing_ok=True)
        raise ValidationError("The file is empty")
    return digest.hexdigest()
