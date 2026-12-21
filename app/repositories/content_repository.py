"""Source passages: hybrid search (pgvector + Postgres full-text) over books that passed every check."""

from collections.abc import Sequence

from sqlalchemy import ColumnElement, Select, delete, func, select
from sqlalchemy.orm import Session

from app.constants.content import BookStatus
from app.models.db import Book, ContentChunk

_TEXT_SEARCH_CONFIG = "english"


class ContentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_many(self, chunks: Sequence[ContentChunk]) -> None:
        self._session.add_all(chunks)

    def delete_for_book(self, book_id: int) -> None:
        self._session.execute(delete(ContentChunk).where(ContentChunk.book_id == book_id))

    def count_for_book(self, book_id: int) -> int:
        return self._session.scalar(select(func.count()).where(ContentChunk.book_id == book_id)) or 0

    def missing_embeddings(self, embedding_model: str, limit: int) -> Sequence[ContentChunk]:
        query = select(ContentChunk).where(_needs_embedding(embedding_model)).order_by(ContentChunk.id).limit(limit)
        return self._session.scalars(query).all()

    def count_missing_embeddings(self, embedding_model: str) -> int:
        return int(
            self._session.scalar(
                select(func.count()).select_from(ContentChunk).where(_needs_embedding(embedding_model))
            )
            or 0
        )

    def matching_passages_by_book(self, text_hashes: Sequence[str]) -> dict[int, int]:
        """For each ready book: how many of these passage hashes it also contains."""
        rows = self._session.execute(
            select(ContentChunk.book_id, func.count(func.distinct(ContentChunk.text_hash)))
            .join(Book, Book.id == ContentChunk.book_id)
            .where(Book.status == BookStatus.READY, ContentChunk.text_hash.in_(text_hashes))
            .group_by(ContentChunk.book_id)
        )
        return {row[0]: int(row[1]) for row in rows}

    def vector_search(self, embedding: list[float], embedding_model: str, limit: int) -> Sequence[ContentChunk]:
        query = _searchable().where(ContentChunk.embedding_model == embedding_model)
        query = query.order_by(ContentChunk.embedding.cosine_distance(embedding)).limit(limit)
        return self._session.scalars(query).all()

    def keyword_search(self, query_text: str, limit: int) -> Sequence[ContentChunk]:
        document = func.to_tsvector(_TEXT_SEARCH_CONFIG, ContentChunk.text)
        query = func.websearch_to_tsquery(_TEXT_SEARCH_CONFIG, query_text)
        statement = _searchable().where(document.op("@@")(query))
        statement = statement.order_by(func.ts_rank_cd(document, query).desc()).limit(limit)
        return self._session.scalars(statement).all()


def _searchable() -> Select[ContentChunk]:
    """Passages of ready books only: a book still being checked, or rejected, is never cited."""
    return select(ContentChunk).join(Book, Book.id == ContentChunk.book_id).where(Book.status == BookStatus.READY)


def _needs_embedding(embedding_model: str) -> ColumnElement[bool]:
    return (ContentChunk.embedding_model.is_(None)) | (ContentChunk.embedding_model != embedding_model)
