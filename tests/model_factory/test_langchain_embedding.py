"""The LangChain embedding adapter: unchanged model ids, and provider failures reported as EmbeddingError."""

import httpx
import pytest
from langchain_core.embeddings import Embeddings
from pydantic import SecretStr

from app.config.settings import Settings
from app.model_factory.embeddings.base import EmbeddingError
from app.model_factory.embeddings.factory import build_embedding_model
from app.model_factory.embeddings.langchain_embedding import LangChainEmbeddingModel


class UnreachableEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise httpx.ConnectError("connection refused")

    def embed_query(self, text: str) -> list[float]:
        raise httpx.ConnectError("connection refused")


def test_build_embedding_model_openai_compatible_keeps_model_id_format() -> None:
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None, embedding_provider="gemini", gemini_api_key=SecretStr("k"), embedding_dimensions=256
    )
    model = build_embedding_model(settings)
    assert isinstance(model, LangChainEmbeddingModel)
    assert model.model_id == "gemini:gemini-embedding-001:256"


def test_embed_query_provider_failure_becomes_embedding_error() -> None:
    model = LangChainEmbeddingModel(UnreachableEmbeddings(), "test:unreachable:default")
    with pytest.raises(EmbeddingError, match="connection refused"):
        model.embed_query("caching")
