"""The library rules against Postgres: every upload check, the 5-book limit, and removal.

Uploads are processed inline (no worker thread) so each test sees the final status at once.
"""

import io
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.constants.content import MAX_BOOKS, BookStatus
from app.core.background import InlineQueue
from app.core.container import Container
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.ingestion.book_inspection import passage_hash
from app.ingestion.book_loader import read_book
from app.ingestion.chunker import Passage
from app.model_factory.embeddings.hashing_embedding import HashingEmbedding
from app.models.db import ContentChunk
from app.models.schemas.admin_schema import BookView
from app.repositories.content_repository import ContentRepository
from app.services.content_service import ContentService
from app.services.library_service import LibraryService
from tests.conftest import SAMPLE_BOOK_TITLE, library_for

pytestmark = pytest.mark.integration


def _system_design_book(title: str, topic_note: str) -> bytes:
    """A small book that covers 3 curriculum topics; `topic_note` makes its passages unique."""
    return f"""# {title}
## Load balancing in {topic_note}
A load balancer spreads requests over many servers in {topic_note}, so no single server becomes a bottleneck.
## Caching in {topic_note}
A cache keeps popular results of {topic_note} in memory, so repeated reads do not reach the database at all.
## Replication in {topic_note}
Replication keeps copies of the {topic_note} data on several machines, so a replica can take over on failure.
""".encode()


@pytest.fixture
def library(container: Container, tmp_path: Path) -> Iterator[LibraryService]:
    service = library_for(container.database, tmp_path)
    yield service
    for book in service.list_books():  # leave only the shared sample book behind
        if book.title != SAMPLE_BOOK_TITLE:
            service.remove(book.id)


def _upload(library: LibraryService, title: str, content: bytes, name: str = "book.md") -> BookView:
    queued = library.submit_upload(name, io.BytesIO(content), title, uploaded_by=None)
    return next(book for book in library.list_books() if book.id == queued.id)


def test_upload_valid_book_becomes_ready_and_its_passages_are_cited(
    library: LibraryService, container: Container
) -> None:
    book = _upload(
        library, "Notes on the Orchard Service", _system_design_book("Notes on the Orchard Service", "orchard")
    )

    assert book.status == BookStatus.READY and book.passage_count >= 3
    passages = container.content.search_book("orchard cache memory", limit=4)
    assert any(passage.source == "Notes on the Orchard Service" for passage in passages)


def test_upload_title_not_in_the_file_is_rejected_with_the_files_own_title(library: LibraryService) -> None:
    book = _upload(library, "A Completely Different Title", _system_design_book("Notes on Kestrel", "kestrel"))

    assert book.status == BookStatus.REJECTED
    assert book.rejection_reason and "Notes on Kestrel" in book.rejection_reason


def test_upload_book_not_about_system_design_is_rejected(library: LibraryService) -> None:
    novel = b"# A Quiet Harbour\n## One\nThe boats came home at dusk and the gulls followed them across the bay.\n"
    book = _upload(library, "A Quiet Harbour", novel)

    assert book.status == BookStatus.REJECTED
    assert book.rejection_reason and "Not a system design book" in book.rejection_reason


def test_upload_same_book_under_another_title_is_rejected(library: LibraryService) -> None:
    body = _system_design_book("Notes on Heron", "heron")
    assert _upload(library, "Notes on Heron", body).status == BookStatus.READY

    renamed = body.replace(b"# Notes on Heron", b"# Heron Systems Handbook")
    book = _upload(library, "Heron Systems Handbook", renamed)

    assert book.status == BookStatus.REJECTED
    assert book.rejection_reason and "Notes on Heron" in book.rejection_reason


def test_upload_exactly_the_same_file_again_is_409(library: LibraryService) -> None:
    body = _system_design_book("Notes on Wren", "wren")
    _upload(library, "Notes on Wren", body)

    with pytest.raises(ConflictError, match="same content"):
        _upload(library, "Another title for Wren", body)


def test_upload_same_title_as_a_loaded_book_is_409(library: LibraryService) -> None:
    _upload(library, "Notes on Plover", _system_design_book("Notes on Plover", "plover"))

    with pytest.raises(ConflictError, match="title"):
        _upload(library, "notes  on PLOVER!", _system_design_book("Notes on Plover", "plover two"))


def test_upload_beyond_the_book_limit_is_409_until_one_is_removed(library: LibraryService) -> None:
    uploaded = [
        _upload(library, f"Notes on Bird {n}", _system_design_book(f"Notes on Bird {n}", f"bird {n}"))
        for n in range(MAX_BOOKS - 1)  # the shared sample book is already in the library
    ]
    assert library.free_slots() == 0

    with pytest.raises(ConflictError, match="already has 5 books"):
        _upload(library, "Notes on Bird Six", _system_design_book("Notes on Bird Six", "bird six"))

    library.remove(uploaded[0].id)
    assert _upload(library, "Notes on Bird Six", _system_design_book("Notes on Bird Six", "bird six")).status == (
        BookStatus.READY
    )


def test_rejected_upload_takes_no_slot_and_its_title_can_be_used_again(library: LibraryService) -> None:
    slots = library.free_slots()
    rejected = _upload(library, "Notes on Swift", b"# Notes on Swift\n## One\nA swift flies over the sea at dawn.\n")
    assert rejected.status == BookStatus.REJECTED and library.free_slots() == slots

    assert _upload(library, "Notes on Swift", _system_design_book("Notes on Swift", "swift")).status == BookStatus.READY


@pytest.mark.parametrize(("name", "content", "error"), [("b.exe", b"MZ", "Unsupported"), ("b.md", b"", "empty")])
def test_upload_wrong_type_or_empty_file_is_refused(
    library: LibraryService, name: str, content: bytes, error: str
) -> None:
    with pytest.raises(ValidationError, match=error):
        _upload(library, "Notes on Nothing", content, name=name)


def test_remove_deletes_the_books_passages(library: LibraryService, container: Container) -> None:
    book = _upload(library, "Notes on the Osprey Service", _system_design_book("Notes on the Osprey Service", "osprey"))
    library.remove(book.id)

    passages = container.content.search_book("osprey cache memory", limit=10)
    assert all(passage.source != "Notes on the Osprey Service" for passage in passages)
    with pytest.raises(NotFoundError):
        library.remove(book.id)


class _NeverRuns:
    """A worker that dies before running anything: the API stopped right after accepting the upload."""

    def submit(self, key: str, job: object) -> bool:
        return True

    def shutdown(self) -> None:
        """Nothing to stop."""


def test_resume_unfinished_finishes_a_book_a_restart_interrupted(
    library: LibraryService, container: Container, tmp_path: Path
) -> None:
    crashed = LibraryService(container.database, container.content, container.curriculum, tmp_path, _NeverRuns())
    queued = crashed.submit_upload(
        "book.md", io.BytesIO(_system_design_book("Notes on Tern", "tern")), "Notes on Tern", None
    )
    assert next(b for b in library.list_books() if b.id == queued.id).status == BookStatus.QUEUED

    assert library.resume_unfinished() == 1  # what the API does at start-up
    assert next(b for b in library.list_books() if b.id == queued.id).status == BookStatus.READY


def test_resume_unfinished_replaces_passages_a_crashed_run_already_stored(
    library: LibraryService, container: Container, tmp_path: Path
) -> None:
    content = _system_design_book("Notes on Heron", "heron")
    crashed = LibraryService(container.database, container.content, container.curriculum, tmp_path, _NeverRuns())
    queued = crashed.submit_upload("book.md", io.BytesIO(content), "Notes on Heron", None)
    with container.database.session() as session:  # what a run that stopped after storing its passages leaves
        ContentRepository(session).add_many(
            [
                ContentChunk(
                    book_id=queued.id,
                    section=passage.section,
                    ordinal=passage.ordinal,
                    url=None,
                    text=passage.text,
                    text_hash=passage_hash(passage.text),
                )
                for passage in _passages(content, tmp_path)
            ]
        )

    assert library.resume_unfinished() == 1
    book = next(b for b in library.list_books() if b.id == queued.id)
    assert book.status == BookStatus.READY, book.rejection_reason
    assert book.passage_count == len(_passages(content, tmp_path))


def _passages(content: bytes, tmp_path: Path) -> list[Passage]:
    path = tmp_path / "copy.md"
    path.write_bytes(content)
    return read_book(path).passages


class _OutageEmbedding(HashingEmbedding):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise ConnectionError("embedding provider unavailable")


def test_embedding_outage_leaves_the_book_unfinished_and_resume_finishes_it(
    library: LibraryService, container: Container, tmp_path: Path
) -> None:
    outage = LibraryService(
        container.database,
        ContentService(container.database, _OutageEmbedding(384)),
        container.curriculum,
        tmp_path,
        InlineQueue(),
    )
    queued = outage.submit_upload(
        "book.md", io.BytesIO(_system_design_book("Notes on Plover", "plover")), "Notes on Plover", None
    )
    book = next(b for b in library.list_books() if b.id == queued.id)
    assert book.status == BookStatus.PROCESSING  # not rejected: the file was fine, the provider was not

    assert library.resume_unfinished() == 1  # the next start-up, with the provider back
    book = next(b for b in library.list_books() if b.id == queued.id)
    assert book.status == BookStatus.READY and book.passage_count > 0
