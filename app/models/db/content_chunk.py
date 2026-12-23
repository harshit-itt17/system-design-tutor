from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.db.base import Base
from app.models.db.book import Book


class ContentChunk(Base):
    """A passage of an uploaded book (books stay in the local database)."""

    __tablename__ = "content_chunks"
    __table_args__ = (
        UniqueConstraint("book_id", "section", "ordinal"),
        # Must match the expression ContentRepository.keyword_search filters on, or Postgres will not use it.
        Index("ix_content_chunks_text_search", text("to_tsvector('english', text)"), postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    section: Mapped[str] = mapped_column(String(300))
    ordinal: Mapped[int] = mapped_column(Integer)
    url: Mapped[str | None] = mapped_column(String(500))
    text: Mapped[str] = mapped_column(Text)
    text_hash: Mapped[str] = mapped_column(String(64), index=True)
    """Of the normalised text: finds the same book uploaded under another title."""
    embedding: Mapped[list[float] | None] = mapped_column(Vector())
    embedding_model: Mapped[str | None] = mapped_column(String(120), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    book: Mapped[Book] = relationship(lazy="joined")

    @property
    def source(self) -> str:
        return self.book.title

    @property
    def citation(self) -> str:
        return f"{self.source}: {self.section}"
