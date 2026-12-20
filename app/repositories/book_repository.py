"""Uploaded books and their processing state."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants.content import BookStatus
from app.models.db import Book

_TAKES_A_SLOT = (BookStatus.QUEUED, BookStatus.PROCESSING, BookStatus.READY)


class BookRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, book_id: int) -> Book | None:
        return self._session.get(Book, book_id)

    def add(self, book: Book) -> Book:
        self._session.add(book)
        self._session.flush()
        return book

    def delete(self, book: Book) -> None:
        self._session.delete(book)

    def list_books(self) -> Sequence[Book]:
        return self._session.scalars(select(Book).order_by(Book.uploaded_at.desc(), Book.id.desc())).all()

    def count_in_library(self) -> int:
        """Books that take one of the library's slots (everything except rejected uploads)."""
        return int(self._session.scalar(select(func.count()).where(Book.status.in_(_TAKES_A_SLOT))) or 0)

    def find_live(self, *, normalised_title: str | None = None, content_hash: str | None = None) -> Book | None:
        """A queued, processing or ready book with this title or this file."""
        query = select(Book).where(Book.status.in_(_TAKES_A_SLOT))
        if normalised_title is not None:
            query = query.where(Book.normalised_title == normalised_title)
        if content_hash is not None:
            query = query.where(Book.content_hash == content_hash)
        return self._session.scalar(query.limit(1))

    def unfinished(self) -> Sequence[Book]:
        """Jobs to resume after a restart."""
        return self._session.scalars(
            select(Book).where(Book.status.in_((BookStatus.QUEUED, BookStatus.PROCESSING))).order_by(Book.id)
        ).all()
