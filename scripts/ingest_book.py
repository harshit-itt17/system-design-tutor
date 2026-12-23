"""Add a book you own to the library from the command line, with the same checks as an upload.

    python -m scripts.ingest_book /path/to/ddia.pdf --title "Designing Data-Intensive Applications"

Or upload it from the Library page in the UI (POST /api/v1/admin/books). Here the book is processed straight away
(no background worker), so the command ends when the book is ready or rejected.
"""

import argparse
import sys
from pathlib import Path

from app.config.settings import get_settings
from app.core.background import InlineQueue
from app.core.database import Database
from app.core.exceptions import TutorError
from app.model_factory.embeddings.factory import build_embedding_model
from app.services.content_service import ContentService
from app.services.curriculum_service import CurriculumService
from app.services.library_service import LibraryService
from app.utils.logger import configure_logging, get_logger

logger = get_logger("ingest_book")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--title", required=True, help="The book's title, as printed in the file")
    args = parser.parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)
    if not args.path.is_file():
        logger.error("File not found: %s", args.path)
        return 1

    database = Database(settings.database_url)
    content = ContentService(database, build_embedding_model(settings))
    books_dir = Path(settings.data_dir) / "books"
    library = LibraryService(database, content, CurriculumService(database), books_dir, InlineQueue())
    try:
        with args.path.open("rb") as file:
            queued = library.submit_upload(args.path.name, file, args.title, uploaded_by=None)
    except TutorError as error:
        logger.error("Upload refused: %s", error)
        return 1
    book = next(book for book in library.list_books() if book.id == queued.id)
    if book.rejection_reason:
        logger.error("Book rejected: %s", book.rejection_reason)
        return 1
    logger.info("%s is ready: %d passages", book.title, book.passage_count)
    return 0


if __name__ == "__main__":
    sys.exit(main())
