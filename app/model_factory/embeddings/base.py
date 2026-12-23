"""Embedding interface: a LangChain `Embeddings` that also names its vector space.

`model_id` is stored beside every vector, so switching models is detectable and vectors from different models
are never compared. Being a LangChain `Embeddings`, any EmbeddingModel plugs into LangChain components as is.
"""

from abc import ABC, abstractmethod

from langchain_core.embeddings import Embeddings


class EmbeddingError(RuntimeError):
    """The embedding provider failed or is misconfigured."""


class EmbeddingModel(Embeddings, ABC):
    def __init__(self, model_id: str) -> None:
        self.model_id = model_id

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]
