"""The tool-calling chat path against Postgres: the model searches the books, then answers with citations."""

from typing import Any

import httpx
import pytest
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.agents.chat_agent import ChatAgent
from app.core.container import Container
from app.model_factory.llm.langchain_llm import LangChainLanguageModel

pytestmark = pytest.mark.integration


class ScriptedToolModel(BaseChatModel):
    """Replies with the scripted messages in order; may first ask for tool calls, like a real model."""

    replies: list[AIMessage]
    max_tokens: int = 1000
    call_log: list[int] = []
    """Shared with the per-call copies the adapter makes (model_copy is shallow)."""

    @property
    def _llm_type(self) -> str:
        return "scripted-tools"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedToolModel":
        return self

    def _generate(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kw: Any
    ) -> ChatResult:
        reply = self.replies[min(len(self.call_log), len(self.replies) - 1)]
        self.call_log.append(1)
        return ChatResult(generations=[ChatGeneration(message=reply)])


class DownToolModel(ScriptedToolModel):
    def _generate(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kw: Any
    ) -> ChatResult:
        raise httpx.ConnectError("connection refused")


def _agent(container: Container, model: BaseChatModel) -> ChatAgent:
    llm = LangChainLanguageModel(model)
    return ChatAgent(llm, container.content, learners=container.learners)


def test_tool_agent_cites_search(container: Container) -> None:
    model = ScriptedToolModel(
        call_log=[],
        replies=[
            AIMessage(content="", tool_calls=[{"name": "search_books", "args": {"query": "cache-aside"}, "id": "t1"}]),
            AIMessage(content="On a miss the application loads the entry and fills the cache [1]."),
        ],
    )
    student = container.learners.create_student("Tool user")

    reply = _agent(container, model).reply(student.id, [], "How does cache-aside work?")

    assert reply.text == "On a miss the application loads the entry and fills the cache [1]."
    assert reply.passages  # what search_books returned, numbered from [1]
    assert len(model.call_log) == 2  # one tool round, then the answer


def test_tool_agent_down_still_cites(container: Container) -> None:
    student = container.learners.create_student("Tool fallback")

    reply = _agent(container, DownToolModel(replies=[])).reply(student.id, [], "What is a load balancer?")

    assert reply.passages
    assert "[1]" in reply.text  # the pipeline's cited source excerpt
