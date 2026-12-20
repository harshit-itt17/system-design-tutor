"""The LangChain adapter: text replies, error translation, and fallback to the second provider."""

from typing import Any

import httpx
import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatResult

from app.model_factory.llm.base import LlmError
from app.model_factory.llm.langchain_llm import LangChainLanguageModel

MESSAGES = [{"role": "user", "content": "What is latency?"}]


class UnreachableChatModel(BaseChatModel):
    """Fails like a provider whose endpoint cannot be reached."""

    max_tokens: int = 100

    @property
    def _llm_type(self) -> str:
        return "unreachable"

    def _generate(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any
    ) -> ChatResult:
        raise httpx.ConnectError("connection refused")


def _replying(text: str) -> GenericFakeChatModel:
    return GenericFakeChatModel(messages=iter([AIMessage(content=text)]))


def test_complete_returns_the_model_text() -> None:
    assert LangChainLanguageModel(_replying("Time per action.")).complete(MESSAGES) == "Time per action."


def test_complete_provider_failure_becomes_llm_error() -> None:
    with pytest.raises(LlmError, match="ConnectError"):
        LangChainLanguageModel(UnreachableChatModel()).complete(MESSAGES)


def test_complete_primary_down_falls_back_to_second_provider() -> None:
    llm = LangChainLanguageModel(UnreachableChatModel(), fallback=_replying("From the fallback model."))
    assert llm.complete(MESSAGES) == "From the fallback model."
