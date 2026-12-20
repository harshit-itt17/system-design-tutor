"""Deterministic bag-of-words hashing vectors: no download, no network.

For tests, CI, and air-gapped demos only. Retrieval quality is keyword-level.
"""

import hashlib
import math

from app.constants.model_providers import HASHING_EMBEDDING_DIMENSIONS
from app.model_factory.embeddings.base import EmbeddingModel


class HashingEmbedding(EmbeddingModel):
    def __init__(self, dimensions: int = HASHING_EMBEDDING_DIMENSIONS) -> None:
        super().__init__(f"hashing:{dimensions}")
        self._dimensions = dimensions

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dimensions
        for token in _tokens(text):
            digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "big") % self._dimensions
            vector[bucket] += 1.0 if digest[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


def _tokens(text: str) -> list[str]:
    """Lowercase ASCII words: every other character separates tokens."""
    return "".join(ch if ch.isascii() and ch.isalnum() else " " for ch in text.lower()).split()
