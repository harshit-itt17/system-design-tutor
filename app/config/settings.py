"""Runtime settings read from the environment (and `.env`): secrets and values that differ per machine.

Fixed behaviour (tutoring policy, timeouts, provider defaults) lives in app/constants/.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LlmProviderName = Literal["groq", "gemini", "bedrock", "openai_compatible", "offline"]
EmbeddingProviderName = Literal["fastembed", "gemini", "bedrock", "openai_compatible", "hashing"]


class Settings(BaseSettings):
    """Every value can be overridden by an env var of the same name in upper case."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    cors_allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:8501"])

    # --- Auth secrets ---
    jwt_secret_key: SecretStr = SecretStr("change-me-to-a-long-random-string")
    # This admin account is created at startup if it does not exist.
    bootstrap_admin_username: str = "admin"
    bootstrap_admin_password: SecretStr | None = None

    # --- Tracing (optional): on when both Langfuse keys are set. ---
    langfuse_public_key: SecretStr | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    # --- Storage ---
    database_url: str = "postgresql+psycopg://tutor:tutor@127.0.0.1:5432/tutor"
    data_dir: str = "./data"

    # --- LLM: the tutor's main model. `llm_model` overrides the provider default. ---
    llm_provider: LlmProviderName = "groq"
    llm_model: str | None = None
    # Optional second provider: used when the main one fails.
    fallback_llm_provider: LlmProviderName | None = None
    fallback_llm_model: str | None = None

    groq_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    aws_region: str = "us-east-1"
    aws_access_key_id: SecretStr | None = None
    aws_secret_access_key: SecretStr | None = None
    # Any other OpenAI-compatible server: Ollama, vLLM, LM Studio, OpenAI.
    openai_compatible_base_url: str = "http://localhost:11434/v1"
    openai_compatible_api_key: SecretStr | None = None

    # --- Embeddings: same factory idea. Switching model? Run `python -m scripts.reindex`. ---
    embedding_provider: EmbeddingProviderName = "fastembed"
    embedding_model: str | None = None
    embedding_dimensions: int | None = None
    """Requested output size, for models that support it (Gemini, Bedrock Titan v2, OpenAI)."""

    @field_validator(
        "groq_api_key",
        "gemini_api_key",
        "aws_access_key_id",
        "aws_secret_access_key",
        "openai_compatible_api_key",
        "llm_model",
        "fallback_llm_provider",
        "fallback_llm_model",
        "embedding_model",
        "embedding_dimensions",
        "bootstrap_admin_password",
        "langfuse_public_key",
        "langfuse_secret_key",
        mode="before",
    )
    @classmethod
    def treat_blank_as_unset(cls, value: object) -> object:
        """`KEY=` in a .env file means "not set", not an empty value."""
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_tracing_enabled(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)

    @model_validator(mode="after")
    def reject_default_secrets_in_production(self) -> "Settings":
        is_default_secret = "change-me" in self.jwt_secret_key.get_secret_value()
        if self.is_production and is_default_secret:
            raise ValueError("Set JWT_SECRET_KEY to a long random value in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
