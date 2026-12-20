"""The LanguageModel interface implemented with LangChain chat models.

- Transport retries (throttling, 5xx, timeouts) are the provider SDK's own (`max_retries` on the chat model),
  which honour Retry-After headers.
- `.with_fallbacks()` switches to the second provider (VERIFIER_LLM_PROVIDER) when the first one fails.
- Structured output uses `.with_structured_output()` (the provider's native tool calling / JSON schema), and
  `.with_retry()` asks again when the reply does not validate.
- Every failure leaves this module as LlmError, so agents keep one simple fallback path.
"""

from collections.abc import Iterator
from typing import Any, cast

import botocore.exceptions
import groq
import httpx
import openai
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_core.runnables import Runnable, RunnableConfig, RunnableLambda
from langchain_core.tools import BaseTool
from langgraph.errors import GraphRecursionError
from langgraph.graph.state import CompiledStateGraph
from pydantic import ValidationError

from app.constants.chat import TOOL_LOOP_MAX_STEPS
from app.constants.llm_budgets import DEFAULT_MAX_TOKENS, STRUCTURED_OUTPUT_ATTEMPTS
from app.graph.tool_loop_graph import AGENT_NODE, build_tool_loop
from app.model_factory.llm.base import DEFAULT_PURPOSE, ChatMessage, LanguageModel, LlmError, SchemaT, ToolAgent
from app.services.tracing import trace_generation, trace_span

_PROVIDER_ERRORS: tuple[type[Exception], ...] = (
    openai.OpenAIError,
    groq.GroqError,
    botocore.exceptions.BotoCoreError,
    botocore.exceptions.ClientError,
    httpx.HTTPError,
)
_INVALID_OUTPUT_ERRORS: tuple[type[Exception], ...] = (OutputParserException, ValidationError)
_TOOL_LOOP_ERRORS: tuple[type[Exception], ...] = (*_PROVIDER_ERRORS, *_INVALID_OUTPUT_ERRORS, GraphRecursionError)


class LangChainLanguageModel(LanguageModel):
    def __init__(self, chat_model: BaseChatModel, fallback: BaseChatModel | None = None) -> None:
        super().__init__(model_name(chat_model))
        self._chat_model = chat_model
        self._fallback = fallback

    def complete(
        self, messages: list[ChatMessage], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> str:
        chain = self._with_fallback(lambda model: _budgeted(model, max_tokens))
        with trace_generation(self.model, messages, name=purpose) as generation:
            reply: AIMessage = _invoke(chain, messages, purpose)
            text = reply.text if isinstance(reply.text, str) else str(reply.content)
            generation.record_output(text, usage=_usage(reply))
        return text

    def complete_structured(
        self,
        messages: list[ChatMessage],
        schema: type[SchemaT],
        *,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        purpose: str = DEFAULT_PURPOSE,
    ) -> SchemaT:
        chain = self._with_fallback(
            lambda model: (
                _malformed_tool_call_is_invalid_output(
                    _budgeted(model, max_tokens).with_structured_output(schema, include_raw=True)
                )
                | RunnableLambda(_require_parsed)
            ).with_retry(retry_if_exception_type=_INVALID_OUTPUT_ERRORS, stop_after_attempt=STRUCTURED_OUTPUT_ATTEMPTS)
        )
        with trace_generation(self.model, messages, name=purpose) as generation:
            output: dict[str, Any] = _invoke(chain, messages, purpose)
            result = output["parsed"]
            if not isinstance(result, schema):
                raise LlmError(f"Model did not return a {schema.__name__}")
            generation.record_output(result.model_dump_json(), usage=_usage(output["raw"]))
        return result

    def stream(
        self, messages: list[ChatMessage], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> Iterator[str]:
        """Text as it is generated; the trace gets the whole reply and its token usage when it ends."""
        chain = self._with_fallback(lambda model: _budgeted(model, max_tokens))
        with trace_generation(self.model, messages, name=purpose) as generation:
            reply: AIMessageChunk | None = None
            try:
                for chunk in chain.stream(messages, config={"run_name": purpose}):
                    reply = chunk if reply is None else reply + chunk
                    if chunk.text:
                        yield chunk.text
            except (*_PROVIDER_ERRORS, *_INVALID_OUTPUT_ERRORS) as error:
                raise LlmError(f"{type(error).__name__}: {error}") from error
            generation.record_output(reply.text if reply else "", usage=_usage(reply))

    def tool_agent(
        self, tools: list[BaseTool], *, max_tokens: int = DEFAULT_MAX_TOKENS, purpose: str = DEFAULT_PURPOSE
    ) -> ToolAgent:
        fallback = _budgeted(self._fallback, max_tokens) if self._fallback else None
        graph = build_tool_loop(_budgeted(self._chat_model, max_tokens), tools, fallback)
        return LangChainToolAgent(graph, self.model, purpose)

    def _with_fallback(self, build_chain: Any) -> Runnable[Any, Any]:
        chain: Runnable[Any, Any] = build_chain(self._chat_model)
        if self._fallback is None:
            return chain
        return chain.with_fallbacks([build_chain(self._fallback)])


def model_name(chat_model: BaseChatModel) -> str:
    """Provider-agnostic model id: chat model classes name the field differently."""
    for field in ("model_name", "model", "model_id"):
        value = getattr(chat_model, field, None)
        if isinstance(value, str):
            return value
    return type(chat_model).__name__


def _budgeted(chat_model: BaseChatModel, max_tokens: int) -> BaseChatModel:
    """The same model with this call's output budget (every supported chat model has `max_tokens`)."""
    return chat_model.model_copy(update={"max_tokens": max_tokens})


def _invoke(chain: Runnable[Any, Any], messages: list[ChatMessage], purpose: str) -> Any:
    try:
        return chain.invoke(messages, config={"run_name": purpose})
    except (*_PROVIDER_ERRORS, *_INVALID_OUTPUT_ERRORS) as error:
        raise LlmError(f"{type(error).__name__}: {error}") from error


_MALFORMED_TOOL_CALL_CODE = "tool_use_failed"
"""Groq's 400 when the model wrote tool-call arguments that are not valid JSON: a bad reply, not a bad request."""


def _malformed_tool_call_is_invalid_output(structured: Runnable[Any, Any]) -> Runnable[Any, Any]:
    """Report a malformed tool call as invalid output, so it is asked again like any reply that misses the schema."""

    def invoke(messages: Any, config: RunnableConfig) -> Any:
        try:
            return structured.invoke(messages, config)
        except (groq.BadRequestError, openai.BadRequestError) as error:
            if _MALFORMED_TOOL_CALL_CODE not in str(error):
                raise
            raise OutputParserException(f"Malformed tool call: {error}") from error

    return RunnableLambda(invoke)


def _require_parsed(output: Any) -> dict[str, Any]:
    """with_structured_output(include_raw=True) reports a bad reply instead of raising; raise so it is retried."""
    if output.get("parsing_error") is not None or output.get("parsed") is None:
        raise OutputParserException(f"Reply did not match the schema: {output.get('parsing_error')}")
    return output


def _usage(message: Any) -> dict[str, int] | None:
    """Token counts reported by the provider, for cost and latency per agent in the traces."""
    usage = getattr(message, "usage_metadata", None)
    if not usage:
        return None
    return {"input": usage["input_tokens"], "output": usage["output_tokens"], "total": usage["total_tokens"]}


class LangChainToolAgent(ToolAgent):
    """Runs the LangGraph tool loop; streams only the final answer (tool-call steps are not shown)."""

    def __init__(self, graph: CompiledStateGraph, model: str, purpose: str) -> None:
        self._graph = graph
        self._model = model
        self._purpose = purpose

    def answer(self, messages: list[ChatMessage]) -> str:
        with trace_span(self._purpose, {"model": self._model, "messages": messages}) as span:
            try:
                state = self._graph.invoke({"messages": messages}, config=self._config())
            except _TOOL_LOOP_ERRORS as error:
                raise LlmError(f"{type(error).__name__}: {error}") from error
            final = state["messages"][-1]
            text = final.text if isinstance(final.text, str) else str(final.content)
            span.record_output(text)
        return text

    def stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        with trace_span(self._purpose, {"model": self._model, "messages": messages}) as span:
            pieces = []
            try:
                updates = self._graph.stream({"messages": messages}, config=self._config(), stream_mode="messages")
                for chunk, metadata in cast(Iterator[tuple[Any, dict[str, Any]]], updates):
                    is_answer_text = (  # streamed chunks, or whole messages from models that do not stream
                        metadata.get("langgraph_node") == AGENT_NODE
                        and isinstance(chunk, AIMessage)
                        and not chunk.tool_calls
                        and not getattr(chunk, "tool_call_chunks", None)
                        and chunk.text
                    )
                    if is_answer_text:
                        pieces.append(chunk.text)
                        yield chunk.text
            except _TOOL_LOOP_ERRORS as error:
                raise LlmError(f"{type(error).__name__}: {error}") from error
            span.record_output("".join(pieces))

    def _config(self) -> RunnableConfig:
        return {"recursion_limit": TOOL_LOOP_MAX_STEPS, "run_name": self._purpose}
