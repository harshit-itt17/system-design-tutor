"""LLM interface. Agents depend on this, never on a concrete provider or on LangChain directly."""

from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import TypeVar

from langchain_core.tools import BaseTool
from pydantic import BaseModel

from app.constants.llm_budgets import DEFAULT_MAX_TOKENS

ChatMessage = dict[str, str]
"""A chat message: {"role": "system" | "user" | "assistant", "content": ...} (LangChain accepts this shape)."""

SchemaT = TypeVar("SchemaT", bound=BaseModel)

DEFAULT_PURPOSE = "llm"
"""Name of an LLM call in traces when the caller gives none; agents pass e.g. "content.lesson"."""


class LlmError(RuntimeError):
    """Any LLM failure. Agents catch this and fall back to a non-LLM path."""


class LlmUnavailableError(LlmError):
    """No LLM is configured (offline mode) or the provider could not be reached."""


class ToolAgent(ABC):
    """A model that may call tools (LangChain tools) in a loop before it answers."""

    @abstractmethod
    def answer(self, messages: list[ChatMessage]) -> str:
        """The final answer after any tool calls. Raises LlmError on any failure."""

    @abstractmethod
    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        """The final answer's text as it is generated. Raises LlmError (possibly mid-way) on any failure."""


class LanguageModel(ABC):
    def __init__(self, model: str) -> None:
        self.model = model

    def tool_agent(
        self, tools: list[BaseTool], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> ToolAgent | None:
        """An agent that can call `tools`, or None when this model cannot (offline mode, test fakes)."""
        return None

    @abstractmethod
    def complete(
        self, messages: list[ChatMessage], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> str:
        """The model's text reply. `purpose` names the call in traces. Raises LlmError on any failure."""

    @abstractmethod
    def complete_structured(
        self,
        messages: list[ChatMessage],
        schema: type[SchemaT],
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        purpose: str = DEFAULT_PURPOSE,
    ) -> SchemaT:
        """A reply validated against `schema`. `purpose` names the call in traces. Raises LlmError on any failure."""

    @abstractmethod
    def stream(
        self, messages: list[ChatMessage], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> Iterator[str]:
        """The text reply in pieces as they are generated. Raises LlmError (possibly mid-way) on any failure."""
