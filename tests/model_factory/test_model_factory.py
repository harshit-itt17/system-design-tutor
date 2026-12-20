import pytest
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.config.settings import Settings
from app.constants.model_providers import GEMINI_BASE_URL, GEMINI_DEFAULT_MODEL
from app.core.exceptions import ConfigurationError
from app.model_factory.embeddings.factory import build_embedding_model
from app.model_factory.llm.base import LlmUnavailableError
from app.model_factory.llm.factory import build_chat_model, build_llm


def _settings(**values: object) -> Settings:
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_build_chat_model_groq_without_key_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError):
        build_chat_model(_settings(), "groq", None)


def test_build_chat_model_gemini_uses_default_model_and_openai_endpoint() -> None:
    chat_model = build_chat_model(_settings(gemini_api_key=SecretStr("k")), "gemini", None)
    assert isinstance(chat_model, ChatOpenAI)
    assert chat_model.model_name == GEMINI_DEFAULT_MODEL
    assert str(chat_model.openai_api_base).startswith(GEMINI_BASE_URL)


def test_build_chat_model_explicit_model_overrides_default() -> None:
    chat_model = build_chat_model(_settings(groq_api_key=SecretStr("k")), "groq", "llama-3.3-70b")
    assert isinstance(chat_model, ChatGroq)
    assert chat_model.model_name == "llama-3.3-70b"


def test_build_llm_offline_fails_fast_so_agents_take_fallback_paths() -> None:
    llm = build_llm(_settings(llm_provider="offline"))
    with pytest.raises(LlmUnavailableError):
        llm.complete([{"role": "user", "content": "hi"}])


def test_build_embedding_model_hashing_is_deterministic_and_normalised() -> None:
    model = build_embedding_model(_settings(embedding_provider="hashing", embedding_dimensions=64))
    first, second = model.embed_query("consistent hashing"), model.embed_query("consistent hashing")
    assert first == second
    assert len(first) == 64
    assert abs(sum(v * v for v in first) - 1.0) < 1e-6


def test_settings_blank_env_value_is_treated_as_unset() -> None:
    assert _settings(groq_api_key="  ").groq_api_key is None
