"""The concept graph and retrieval against the seeded database."""

import pytest

from app.core.container import Container

pytestmark = pytest.mark.integration


def test_get_ancestors_walks_the_graph_transitively(container: Container) -> None:
    hashing = container.curriculum.get_concept_by_key("consistent_hashing")
    keys = {concept.key for concept, _ in container.curriculum.get_ancestors(hashing.id)}
    assert {"partitioning", "replication"} <= keys


def test_hybrid_search_returns_cited_passages(container: Container) -> None:
    passages = container.content.search_book("cache-aside read from storage on a miss", limit=2)
    assert passages
    assert any("cache" in passage.text.lower() for passage in passages)
    assert all(passage.citation.startswith("Sample system design notes") for passage in passages)
