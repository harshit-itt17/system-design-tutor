from app.agents.chat_agent import ChatAgent, _retrieval_query
from app.model_factory.llm.base import ChatMessage, LlmUnavailableError
from app.models.schemas.tutor_schema import Passage
from tests.fakes import ScriptedLlm


def test_follow_up_adds_last_question() -> None:
    history = [
        {"role": "user", "content": "What is consistent hashing?"},
        {"role": "assistant", "content": "It maps keys onto a ring [1]."},
    ]
    assert _retrieval_query(history, "Why is that useful?") == "Why is that useful? What is consistent hashing?"


def test_first_query_is_unchanged() -> None:
    assert _retrieval_query([], "What is sharding?") == "What is sharding?"


class _RecordingContent:
    """Stands in for ContentService: remembers the search query, returns one passage."""

    def __init__(self) -> None:
        self.queries: list[str] = []

    def search_book(self, query: str, limit: int) -> list[Passage]:
        self.queries.append(query)
        return [Passage(chunk_id=1, source="ddia", section="Replication", text="Leaders replicate writes.")]


def _agent(llm: ScriptedLlm, content: _RecordingContent) -> ChatAgent:
    return ChatAgent(llm, content)  # type: ignore[arg-type]


HISTORY = [
    {"role": "user", "content": "What is leader-based replication?"},
    {"role": "assistant", "content": "One leader takes writes and followers copy them [1]."},
]


def test_follow_up_is_rewritten() -> None:
    def reply(messages: list[ChatMessage]) -> str:
        is_rewrite = "standalone search query" in messages[-1]["content"]
        return "leader failover in leader-based replication" if is_rewrite else "Followers take over [1]."

    content = _RecordingContent()
    result = _agent(ScriptedLlm(reply), content).reply(1, HISTORY, "What happens when it fails?")

    assert content.queries == ["leader failover in leader-based replication"]
    assert result.search_query == "leader failover in leader-based replication"


def test_first_message_not_rewritten() -> None:
    llm = ScriptedLlm(lambda _: "Replication keeps copies of data on several machines [1].")
    content = _RecordingContent()
    _agent(llm, content).reply(1, [], "What is replication?")

    assert content.queries == ["What is replication?"]
    assert len(llm.calls) == 1


def test_rewrite_down_uses_history() -> None:
    def unavailable(_: list[ChatMessage]) -> str:
        raise LlmUnavailableError("down")

    content = _RecordingContent()
    result = _agent(ScriptedLlm(unavailable), content).reply(1, HISTORY, "Why?")

    assert content.queries == ["Why? What is leader-based replication?"]
    assert "[1]" in result.text  # the offline reply still cites the source


def test_uncited_reply_not_grounded() -> None:
    uncited = "Failover promotes a follower to leader, and clients must be redirected to the new leader quickly."
    result = _agent(ScriptedLlm(lambda _: uncited), _RecordingContent()).reply(1, [], "What is failover?")

    assert result.is_grounded is False
