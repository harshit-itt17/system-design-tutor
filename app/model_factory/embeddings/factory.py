"""Builds the configured embedding model. Add a provider here and in `EmbeddingProviderName`.

Model ids keep the format they had before the move to LangChain ("{provider}:{model}:{dimensions}"), so vectors
already stored stay valid.
"""

from pathlib import Path

from pydantic import SecretStr

from app.config.settings import Settings
from app.constants import model_providers as providers
from app.core.exceptions import ConfigurationError
from app.model_factory.embeddings.base import EmbeddingModel
from app.model_factory.embeddings.langchain_embedding import LangChainEmbeddingModel


def build_embedding_model(settings: Settings) -> EmbeddingModel:
    provider = settings.embedding_provider
    dimensions = settings.embedding_dimensions
    if provider == "hashing":
        from app.model_factory.embeddings.hashing_embedding import HashingEmbedding

        return HashingEmbedding(dimensions or providers.HASHING_EMBEDDING_DIMENSIONS)

    if provider == "fastembed":
        from app.model_factory.embeddings.fastembed_embedding import FastEmbedEmbedding

        return FastEmbedEmbedding(
            model_name=settings.embedding_model or providers.FASTEMBED_DEFAULT_MODEL,
            cache_dir=str(Path(settings.data_dir) / "models"),
        )

    if provider == "bedrock":
        from langchain_aws import BedrockEmbeddings

        from app.utils.aws import bedrock_runtime_client

        model = settings.embedding_model or providers.BEDROCK_DEFAULT_EMBEDDING_MODEL
        bedrock = BedrockEmbeddings(
            model_id=model,
            client=bedrock_runtime_client(settings),
            model_kwargs={"dimensions": dimensions} if dimensions else None,
            normalize=True,
        )
        return LangChainEmbeddingModel(bedrock, f"bedrock:{model}:{dimensions or 'default'}")

    from langchain_openai import OpenAIEmbeddings

    if provider == "gemini":
        if settings.gemini_api_key is None:
            raise ConfigurationError("GEMINI_API_KEY must be set when EMBEDDING_PROVIDER=gemini")
        base_url, default_model, api_key = (
            providers.GEMINI_BASE_URL,
            providers.GEMINI_DEFAULT_EMBEDDING_MODEL,
            settings.gemini_api_key,
        )
    else:  # any OpenAI-compatible server: Ollama, vLLM, OpenAI
        base_url = settings.openai_compatible_base_url
        default_model = providers.OPENAI_COMPATIBLE_DEFAULT_EMBEDDING_MODEL
        api_key = settings.openai_compatible_api_key or SecretStr(providers.OPENAI_COMPATIBLE_PLACEHOLDER_API_KEY)
    model = settings.embedding_model or default_model
    openai_compatible = OpenAIEmbeddings(
        model=model,
        base_url=base_url,
        api_key=api_key,
        dimensions=dimensions,
        chunk_size=providers.EMBEDDING_BATCH_SIZE,
        timeout=providers.LLM_TIMEOUT_SECONDS,
        max_retries=providers.LLM_MAX_RETRIES,
        check_embedding_ctx_length=False,  # token-length splitting is OpenAI-specific; other servers take text
    )
    return LangChainEmbeddingModel(openai_compatible, f"{provider}:{model}:{dimensions or 'default'}")
