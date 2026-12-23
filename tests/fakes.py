"""Test doubles shared by unit and integration tests."""

from collections.abc import Callable, Iterator

from pydantic import ValidationError

from app.constants.llm_budgets import DEFAULT_MAX_TOKENS
from app.model_factory.llm.base import DEFAULT_PURPOSE, ChatMessage, LanguageModel, LlmError, SchemaT


class ScriptedLlm(LanguageModel):
    """Replies with `reply(messages)` (JSON text for structured calls); records every call."""

    def __init__(self, reply: Callable[[list[ChatMessage]], str]) -> None:
        super().__init__("scripted")
        self._reply = reply
        self.calls: list[list[ChatMessage]] = []

    def complete(
        self, messages: list[ChatMessage], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> str:
        self.calls.append(messages)
        return self._reply(messages)

    def complete_structured(
        self,
        messages: list[ChatMessage],
        schema: type[SchemaT],
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        purpose: str = DEFAULT_PURPOSE,
    ) -> SchemaT:
        reply = self.complete(messages, max_tokens=max_tokens)
        try:
            return schema.model_validate_json(reply)
        except ValidationError as error:  # the real adapter reports invalid output the same way
            raise LlmError(f"Model did not return a valid {schema.__name__}") from error

    def stream(
        self, messages: list[ChatMessage], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> Iterator[str]:
        """The scripted reply, word by word, as a streaming model would send it."""
        words = self.complete(messages, max_tokens=max_tokens, purpose=purpose).split(" ")
        yield from (word if index == 0 else f" {word}" for index, word in enumerate(words))
