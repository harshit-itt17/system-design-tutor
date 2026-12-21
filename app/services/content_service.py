"""Retrieval over the uploaded books (tool: search_book) and embedding their passages.

search_book runs hybrid retrieval: pgvector similarity search and Postgres full-text search, merged with
reciprocal rank fusion.

Passages are embedded with a contextual header ("Designing Data-Intensive Applications · Chapter 5") so that
where a passage sits in its book is part of what is searched. Each step is traced as a Langfuse span.
"""

from collections.abc import Sequence

from app.constants.retrieval import (
    CANDIDATES_PER_RETRIEVER,
    CONTEXTUAL_VECTOR_SPACE_SUFFIX,
    DEFAULT_PASSAGES,
    EMBED_BATCH,
    RRF_K,
)
from app.core.database import Database
from app.model_factory.embeddings.base import EmbeddingModel
from app.models.db import ContentChunk
from app.models.schemas.tutor_schema import ConceptView, Passage
from app.repositories.content_repository import ContentRepository
from app.services.tracing import trace_span
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ContentService:
    def __init__(self, database: Database, embedding_model: EmbeddingModel) -> None:
        self._database = database
        self._embedding_model = embedding_model
        self.vector_space = f"{embedding_model.model_id}{CONTEXTUAL_VECTOR_SPACE_SUFFIX}"
        """Stored beside every passage vector: the embedding model plus how its input was built."""

    def search_book(self, query: str, limit: int = DEFAULT_PASSAGES) -> list[Passage]:
        """The pipeline above, over every ready book. An empty list means the library does not cover the query."""
        return self._search(query, query, limit)

    def search_topic(self, concept: ConceptView, limit: int = DEFAULT_PASSAGES) -> list[Passage]:
        """Passages that teach a curriculum topic.

        A topic description is long, and keyword search needs every word of its query in one passage, so the
        description finds nothing by keyword. The keyword half searches the topic's own keywords instead (any of
        them); the vector half still searches by meaning with the name and description.
        """
        meaning = f"{concept.name}: {concept.description}"
        keywords = " OR ".join(f'"{keyword}"' for keyword in concept.keywords) or concept.name
        return self._search(meaning, keywords, limit)

    def _search(self, meaning_query: str, keyword_query: str, limit: int) -> list[Passage]:
        with trace_span("retrieval", {"query": meaning_query, "keywords": keyword_query, "limit": limit}) as span:
            ranked = self._hybrid_candidates(meaning_query, keyword_query)[:limit]
            passages = [_to_passage(chunk, score) for chunk, score in ranked]
            span.record_output([passage.citation for passage in passages])
        return passages

    def pending_embeddings(self) -> int:
        with self._database.session() as session:
            return ContentRepository(session).count_missing_embeddings(self.vector_space)

    def embed_pending(self) -> int:
        """Embed every chunk with no vector, or a vector from another model or another input format."""
        total = 0
        while True:
            with self._database.session() as session:
                batch = ContentRepository(session).missing_embeddings(self.vector_space, EMBED_BATCH)
                if not batch:
                    return total
                vectors = self._embedding_model.embed_documents([contextual_text(chunk) for chunk in batch])
                for chunk, vector in zip(batch, vectors, strict=True):
                    chunk.embedding = vector
                    chunk.embedding_model = self.vector_space
            total += len(batch)
            logger.info("Embedded %d passages", total)

    def _hybrid_candidates(self, meaning_query: str, keyword_query: str) -> list[tuple[ContentChunk, float]]:
        with trace_span("hybrid_search", {"query": meaning_query}) as span:
            query_vector = self._embedding_model.embed_query(meaning_query)
            with self._database.session() as session:
                repository = ContentRepository(session)
                semantic = repository.vector_search(query_vector, self.vector_space, CANDIDATES_PER_RETRIEVER)
                lexical = repository.keyword_search(keyword_query, CANDIDATES_PER_RETRIEVER)
            fused = _reciprocal_rank_fusion([semantic, lexical])
            span.record_output([(chunk.id, round(score, 4)) for chunk, score in fused])
        return fused


def contextual_text(chunk: ContentChunk) -> str:
    """What is embedded: where the passage sits in its book, then the passage itself."""
    return f"{chunk.source} · {chunk.section}\n{chunk.text}"


def _reciprocal_rank_fusion(result_lists: Sequence[Sequence[ContentChunk]]) -> list[tuple[ContentChunk, float]]:
    scores: dict[int, float] = {}
    chunks: dict[int, ContentChunk] = {}
    for results in result_lists:
        for rank, chunk in enumerate(results):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + 1.0 / (RRF_K + rank + 1)
            chunks[chunk.id] = chunk
    ranked_ids = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)
    return [(chunks[chunk_id], scores[chunk_id]) for chunk_id in ranked_ids]


def _to_passage(chunk: ContentChunk, score: float) -> Passage:
    return Passage(
        chunk_id=chunk.id,
        source=chunk.source,
        section=chunk.section,
        url=chunk.url,
        text=chunk.text,
        score=round(score, 4),
    )
