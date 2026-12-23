"""Builds the configured LLMs as LangChain chat models. Add a provider here and in `LlmProviderName`."""

from langchain_core.language_models import BaseChatModel
from pydantic import SecretStr

from app.config.settings import LlmProviderName, Settings
from app.constants import model_providers as providers
from app.core.exceptions import ConfigurationError
from app.model_factory.llm.base import LanguageModel
from app.model_factory.llm.langchain_llm import LangChainLanguageModel
from app.model_factory.llm.offline_llm import OfflineLlm


def build_llm(settings: Settings) -> LanguageModel:
    """The tutor's model, falling back to the fallback provider when it fails."""
    primary = build_chat_model(settings, settings.llm_provider, settings.llm_model)
    if primary is None:
        return OfflineLlm()
    fallback = (
        build_chat_model(settings, settings.fallback_llm_provider, settings.fallback_llm_model)
        if settings.fallback_llm_provider
        else None
    )
    return LangChainLanguageModel(primary, fallback)


def build_chat_model(settings: Settings, provider: LlmProviderName, model: str | None) -> BaseChatModel | None:
    """The provider's LangChain chat model, or None for offline mode."""
    if provider == "offline":
        return None
    if provider == "groq":
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=model or providers.GROQ_DEFAULT_MODEL,
            api_key=_require(settings.groq_api_key, "GROQ_API_KEY", provider),
            temperature=providers.LLM_TEMPERATURE,
            timeout=providers.LLM_TIMEOUT_SECONDS,
            max_retries=providers.LLM_MAX_RETRIES,
        )
    if provider == "bedrock":
        from langchain_aws import ChatBedrockConverse

        from app.utils.aws import bedrock_runtime_client

        return ChatBedrockConverse(
            model=model or providers.BEDROCK_DEFAULT_MODEL,
            client=bedrock_runtime_client(settings),
            temperature=providers.LLM_TEMPERATURE,
        )

    from langchain_openai import ChatOpenAI

    if provider == "gemini":
        base_url, default_model = providers.GEMINI_BASE_URL, providers.GEMINI_DEFAULT_MODEL
        api_key = _require(settings.gemini_api_key, "GEMINI_API_KEY", provider)
    else:  # any OpenAI-compatible server: Ollama, vLLM, LM Studio, OpenAI
        base_url, default_model = settings.openai_compatible_base_url, providers.OPENAI_COMPATIBLE_DEFAULT_MODEL
        api_key = settings.openai_compatible_api_key or SecretStr(providers.OPENAI_COMPATIBLE_PLACEHOLDER_API_KEY)
    return ChatOpenAI(
        model=model or default_model,
        base_url=base_url,
        api_key=api_key,
        temperature=providers.LLM_TEMPERATURE,
        timeout=providers.LLM_TIMEOUT_SECONDS,
        max_retries=providers.LLM_MAX_RETRIES,
    )


def _require(value: SecretStr | None, env_name: str, provider: str) -> SecretStr:
    if value is None:
        raise ConfigurationError(f"{env_name} must be set when using the {provider} provider")
    return value
