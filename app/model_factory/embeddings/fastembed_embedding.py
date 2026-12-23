"""Local ONNX embeddings (no API key, no GPU). The model downloads once into the data dir."""

from typing import Any

from app.model_factory.embeddings.base import EmbeddingModel


class FastEmbedEmbedding(EmbeddingModel):
    def __init__(self, model_name: str, cache_dir: str) -> None:
        super().__init__(f"fastembed:{model_name}")
        self._model_name = model_name
        self._cache_dir = cache_dir
        self._model: Any | None = None

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._load().embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._load().query_embed(text))).tolist()

    def _load(self) -> Any:
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(self._model_name, cache_dir=self._cache_dir)
        return self._model
