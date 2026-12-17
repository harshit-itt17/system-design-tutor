from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.constants.content import BOOK_TITLE_MAX_CHARS, FILE_NAME_MAX_CHARS, BookStatus
from app.models.db.base import Base

# A rejected upload keeps its row (so the admin sees why) but must not block uploading the book again.
_NOT_REJECTED = text(f"status <> '{BookStatus.REJECTED.value}'")


class Book(Base):
    """An uploaded book. Its passages are searched only once every check has passed (status READY)."""

    __tablename__ = "books"
    __table_args__ = (
        Index("uq_books_normalised_title", "normalised_title", unique=True, postgresql_where=_NOT_REJECTED),
        Index("uq_books_content_hash", "content_hash", unique=True, postgresql_where=_NOT_REJECTED),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(BOOK_TITLE_MAX_CHARS))
    normalised_title: Mapped[str] = mapped_column(String(BOOK_TITLE_MAX_CHARS))
    file_name: Mapped[str] = mapped_column(String(FILE_NAME_MAX_CHARS))
    stored_path: Mapped[str] = mapped_column(String(500))
    """Where the upload waits until the background job has read it; removed afterwards."""
    content_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(12), default=BookStatus.QUEUED)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    passage_count: Mapped[int] = mapped_column(Integer, default=0)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("students.id", ondelete="SET NULL"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
