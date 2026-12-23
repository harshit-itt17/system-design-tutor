"""No-LLM mode: every call fails fast, so agents take their non-LLM paths.

Lets anyone run the whole app without an API key: lessons become extractive
summaries of the sources, and question generation and graph growth are skipped.
"""

from collections.abc import Iterator

from app.constants.llm_budgets import DEFAULT_MAX_TOKENS
from app.model_factory.llm.base import DEFAULT_PURPOSE, ChatMessage, LanguageModel, LlmUnavailableError, SchemaT

_OFFLINE_MESSAGE = "LLM_PROVIDER=offline: no language model is configured"


class OfflineLlm(LanguageModel):
    def __init__(self) -> None:
        super().__init__("offline")

    def complete(
        self, messages: list[ChatMessage], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> str:
        raise LlmUnavailableError(_OFFLINE_MESSAGE)

    def complete_structured(
        self,
        messages: list[ChatMessage],
        schema: type[SchemaT],
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        purpose: str = DEFAULT_PURPOSE,
    ) -> SchemaT:
        raise LlmUnavailableError(_OFFLINE_MESSAGE)

    def stream(
        self, messages: list[ChatMessage], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> Iterator[str]:
        raise LlmUnavailableError(_OFFLINE_MESSAGE)
