"""The LangChain adapter: text replies, error translation, and fallback to the second provider."""

from typing import Any

import groq
import httpx
import pytest
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatResult
from langchain_core.runnables import RunnableLambda

from app.model_factory.llm.base import LlmError
from app.model_factory.llm.langchain_llm import LangChainLanguageModel, _bad_tool_call_as_parse_error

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


def test_complete_returns_text() -> None:
    assert LangChainLanguageModel(_replying("Time per action.")).complete(MESSAGES) == "Time per action."


def test_provider_error_wrapped() -> None:
    with pytest.raises(LlmError, match="ConnectError"):
        LangChainLanguageModel(UnreachableChatModel()).complete(MESSAGES)


def test_fallback_provider_used() -> None:
    llm = LangChainLanguageModel(UnreachableChatModel(), fallback=_replying("From the fallback model."))
    assert llm.complete(MESSAGES) == "From the fallback model."


def _groq_bad_request(code: str) -> groq.BadRequestError:
    response = httpx.Response(400, request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"))
    return groq.BadRequestError(f"Error code: 400 - {{'code': '{code}'}}", response=response, body=None)


def _raising(error: Exception) -> RunnableLambda:
    def fail(_: Any) -> Any:
        raise error

    return RunnableLambda(fail)


def test_bad_tool_call_retried() -> None:
    with pytest.raises(OutputParserException):
        _bad_tool_call_as_parse_error(_raising(_groq_bad_request("tool_use_failed"))).invoke(MESSAGES)


def test_bad_request_stays_error() -> None:
    with pytest.raises(groq.BadRequestError):
        _bad_tool_call_as_parse_error(_raising(_groq_bad_request("context_length_exceeded"))).invoke(MESSAGES)
