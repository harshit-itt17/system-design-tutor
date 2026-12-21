"""The retrieval pipeline against Postgres: the LangChain retriever, contextual vectors."""

import pytest

from app.constants.retrieval import CONTEXTUAL_VECTOR_SPACE_SUFFIX
from app.core.container import Container
from app.model_factory.embeddings.hashing_embedding import HashingEmbedding
from app.repositories.content_repository import ContentRepository
from app.services import content_service
from app.services.content_service import ContentService

pytestmark = pytest.mark.integration


def test_embed_pending_passages_live_in_the_contextual_vector_space(container: Container) -> None:
    assert container.content.vector_space.endswith(CONTEXTUAL_VECTOR_SPACE_SUFFIX)
    assert container.content.pending_embeddings() == 0


def test_search_topic_finds_passages_by_keyword_when_the_description_matches_none(container: Container) -> None:
    caching = container.curriculum.get_concept_by_key("caching")
    assert caching is not None and caching.keywords
    with container.database.session() as session:  # the description as one keyword query matches no passage
        assert ContentRepository(session).keyword_search(caching.description, limit=5) == []

    passages = container.content.search_topic(caching, limit=3)

    assert any("cache" in passage.text.lower() for passage in passages)


class _FailingEmbedding(HashingEmbedding):
    """Embeds the first `working_calls` batches, then fails like a provider outage."""

    def __init__(self, working_calls: int) -> None:
        super().__init__(384)
        self._working_calls = working_calls

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if self._working_calls == 0:
            raise ConnectionError("embedding provider unavailable")
        self._working_calls -= 1
        return super().embed_documents(texts)


def test_embed_pending_provider_failure_keeps_the_vectors_already_written(
    container: Container, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(content_service, "EMBED_BATCH", 1)
    with container.database.session() as session:  # make two passages need a vector again
        for chunk in ContentRepository(session).missing_embeddings("none", 2):
            chunk.embedding_model = None
    flaky = ContentService(container.database, _FailingEmbedding(working_calls=1))
    assert flaky.pending_embeddings() == 2

    with pytest.raises(ConnectionError):
        flaky.embed_pending()

    assert flaky.pending_embeddings() == 1  # the first batch was saved before the failure
    assert ContentService(container.database, HashingEmbedding(384)).embed_pending() == 1
