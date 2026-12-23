"""Optional Langfuse tracing. Every helper is a no-op when Langfuse keys are not set.

- `trace_turn` opens one root span per tutoring turn, tagged with session and learner ids.
- `langgraph_callbacks` adds a span per LangGraph node.
- `trace_generation` records each LLM call (model, prompt, output) as a generation.
Tracing must never break tutoring, so setup failures are logged and ignored.
"""

import os
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from typing import Any

from app.config.settings import Settings
from app.utils.logger import get_logger

logger = get_logger(__name__)

_is_enabled = False


def configure_tracing(settings: Settings) -> None:
    """Hand the keys to the Langfuse SDK (it reads them from the environment)."""
    global _is_enabled
    _is_enabled = settings.is_tracing_enabled
    if not _is_enabled:
        return
    assert settings.langfuse_public_key and settings.langfuse_secret_key
    os.environ.setdefault("LANGFUSE_PUBLIC_KEY", settings.langfuse_public_key.get_secret_value())
    os.environ.setdefault("LANGFUSE_SECRET_KEY", settings.langfuse_secret_key.get_secret_value())
    os.environ.setdefault("LANGFUSE_HOST", settings.langfuse_host)
    logger.info("Langfuse tracing enabled (%s)", settings.langfuse_host)


class _Generation:
    def __init__(self, observation: Any | None) -> None:
        self._observation = observation

    def record_output(self, output: Any, usage: dict[str, int] | None = None) -> None:
        if self._observation is not None:
            self._observation.update(output=output, **({"usage_details": usage} if usage else {}))


@contextmanager
def trace_turn(name: str, session_id: str, student_id: int, payload: dict[str, Any]) -> Iterator[None]:
    if not _is_enabled:
        yield
        return
    stack = ExitStack()
    try:
        from langfuse import get_client, propagate_attributes

        stack.enter_context(get_client().start_as_current_observation(name=name, as_type="chain", input=payload))
        stack.enter_context(propagate_attributes(session_id=session_id, user_id=str(student_id), trace_name=name))
    except Exception as error:  # tracing is best effort
        stack.close()
        logger.warning("Langfuse tracing unavailable: %s", error)
        yield
        return
    # Keep ExitStack around the yield: caller errors must propagate unchanged.
    with stack:
        yield


@contextmanager
def trace_generation(model: str, messages: list[dict[str, str]], name: str = "llm") -> Iterator[_Generation]:
    """One LLM call (named after the agent step that made it), with input, output and token usage."""
    with _observation(name, messages, model=model) as observation:
        yield observation


@contextmanager
def trace_span(name: str, payload: Any) -> Iterator[_Generation]:
    """One pipeline step (e.g. hybrid search) as a Langfuse span; record its output on the result."""
    with _observation(name, payload) as observation:
        yield observation


@contextmanager
def _observation(name: str, payload: Any, model: str | None = None) -> Iterator[_Generation]:
    """A generation when `model` is given (an LLM call), otherwise a span."""
    if not _is_enabled:
        yield _Generation(None)
        return
    stack = ExitStack()
    try:
        from langfuse import get_client

        client = get_client()
        observation = stack.enter_context(
            client.start_as_current_observation(name=name, as_type="generation", model=model, input=payload)
            if model is not None
            else client.start_as_current_observation(name=name, as_type="span", input=payload)
        )
    except Exception as error:
        stack.close()
        logger.warning("Langfuse tracing unavailable for %s: %s", name, error)
        yield _Generation(None)
        return
    with stack:
        yield _Generation(observation)


def langgraph_callbacks() -> list[Any]:
    if not _is_enabled:
        return []
    try:
        from langfuse.langchain import CallbackHandler

        return [CallbackHandler()]
    except Exception as error:
        logger.warning("Langfuse LangGraph callback unavailable: %s", error)
        return []


def flush_tracing() -> None:
    if _is_enabled:
        from langfuse import get_client

        get_client().flush()
