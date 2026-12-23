"""Any LangChain `Embeddings` (OpenAIEmbeddings, BedrockEmbeddings, ...) as an EmbeddingModel."""

import botocore.exceptions
import httpx
import openai
from langchain_core.embeddings import Embeddings

from app.model_factory.embeddings.base import EmbeddingError, EmbeddingModel

_PROVIDER_ERRORS: tuple[type[Exception], ...] = (
    openai.OpenAIError,
    botocore.exceptions.BotoCoreError,
    botocore.exceptions.ClientError,
    httpx.HTTPError,
    ValueError,  # langchain-aws reports a failed Bedrock call as ValueError
)


class LangChainEmbeddingModel(EmbeddingModel):
    def __init__(self, embeddings: Embeddings, model_id: str) -> None:
        super().__init__(model_id)
        self._embeddings = embeddings

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        try:
            return self._embeddings.embed_documents(texts)
        except _PROVIDER_ERRORS as error:
            raise EmbeddingError(f"{self.model_id} failed: {error}") from error

    def embed_query(self, text: str) -> list[float]:
        try:
            return self._embeddings.embed_query(text)
        except _PROVIDER_ERRORS as error:
            raise EmbeddingError(f"{self.model_id} failed: {error}") from error
