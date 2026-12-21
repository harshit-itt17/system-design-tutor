"""The retrieval pipeline against Postgres: the LangChain retriever, contextual vectors."""

import pytest

from app.constants.retrieval import CONTEXTUAL_VECTOR_SPACE_SUFFIX
from app.core.container import Container
from app.repositories.content_repository import ContentRepository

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
