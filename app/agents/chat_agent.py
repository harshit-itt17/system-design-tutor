"""Chat agent: answers open-ended questions in an ongoing conversation, grounded in the sources."""

from collections.abc import Iterator
from dataclasses import dataclass

from app.agents import prompts
from app.agents.chat_tools import build_chat_tools
from app.agents.teaching_strategies import first_sentences
from app.constants.chat import CHAT_USES_TOOLS, PASSAGES_PER_REPLY, REPLY_MAX_TOKENS
from app.constants.llm_budgets import QUERY_REWRITE_MAX_TOKENS
from app.model_factory.llm.base import ChatMessage, LanguageModel, LlmError, ToolAgent
from app.models.schemas.tutor_schema import Passage
from app.services.content_service import ContentService
from app.services.learner_service import LearnerService
from app.utils.citations import is_grounded, normalize_citations
from app.utils.logger import get_logger

logger = get_logger(__name__)

PARAGRAPH_BREAK = "\n\n"


@dataclass(frozen=True)
class PreparedReply:
    messages: list[ChatMessage]
    passages: list[Passage]
    search_query: str


@dataclass(frozen=True)
class ChatReply:
    text: str
    passages: list[Passage]
    search_query: str
    is_grounded: bool
    """Every substantial paragraph cites a passage that was retrieved for it."""


class ReplyStream:
    """An answer being generated: iterate `pieces`, then `finish` with their text to get the stored reply.
    `passages` fills up while a tool-calling answer searches, so citations match what the model saw."""

    def __init__(self, agent: "ChatAgent", pieces: Iterator[str], passages: list[Passage], search_query: str) -> None:
        self._agent = agent
        self.pieces = pieces
        self.passages = passages
        self.search_query = search_query

    def finish(self, text: str) -> ChatReply:
        text = normalize_citations(text)
        return ChatReply(
            text=text,
            passages=list(self.passages),
            search_query=self.search_query,
            is_grounded=is_grounded(text, self.passages),
        )


class ChatAgent:
    def __init__(
        self,
        llm: LanguageModel,
        content: ContentService,
        learners: LearnerService | None = None,
        uses_tools: bool = CHAT_USES_TOOLS,
    ) -> None:
        self._llm = llm
        self._content = content
        self._learners = learners
        self._uses_tools = uses_tools and learners is not None

    def reply(self, student_id: int, history: list[ChatMessage], message: str) -> ChatReply:
        """`history` is the conversation so far as LLM messages (role user/assistant), oldest first."""
        stream = self.start(student_id, history, message)
        return stream.finish("".join(stream.pieces))

    def start(self, student_id: int, history: list[ChatMessage], message: str) -> "ReplyStream":
        """The answer as a stream of text pieces: the tool-calling agent when available, else the pipeline."""
        cited: list[Passage] = []
        agent = self._tool_agent(student_id, cited) if self._uses_tools else None
        if agent is None:
            prepared = self.prepare(history, message)
            return ReplyStream(self, self.stream_reply(prepared), prepared.passages, prepared.search_query)
        messages = prompts.render(prompts.TOOL_CHAT_PROMPT, history=history, message=message)
        pieces = self._tool_pieces(agent, messages, cited, history, message)
        return ReplyStream(self, pieces, cited, message)

    def prepare(self, history: list[ChatMessage], message: str) -> PreparedReply:
        """Everything before the answer: query rewrite, retrieval and the prompt."""
        search_query = self._standalone_query(history, message)
        passages = self._content.search_book(search_query, limit=PASSAGES_PER_REPLY)
        messages = prompts.render(
            prompts.CONVERSATION_PROMPT,
            history=history,
            message=message,
            passages=prompts.format_passages(passages),
        )
        return PreparedReply(messages=messages, passages=passages, search_query=search_query)

    def stream_reply(self, prepared: PreparedReply) -> Iterator[str]:
        """The answer as it is generated; if the model fails, the cited source excerpt follows what was sent."""
        if not prepared.passages:
            yield _offline_reply(prepared.passages)  # nothing to ground an answer in: say so, never guess
            return
        try:
            yield from self._llm.stream(prepared.messages, max_tokens=REPLY_MAX_TOKENS, purpose="chat.reply")
        except LlmError as error:
            logger.warning("Streaming reply fell back to sources: %s", error)
            yield _offline_reply(prepared.passages)

    def finish(self, prepared: PreparedReply, text: str) -> ChatReply:
        text = normalize_citations(text)
        return ChatReply(
            text=text,
            passages=prepared.passages,
            search_query=prepared.search_query,
            is_grounded=is_grounded(text, prepared.passages),
        )

    def _tool_agent(self, student_id: int, cited: list[Passage]) -> ToolAgent | None:
        assert self._learners is not None  # guaranteed by _uses_tools
        tools = build_chat_tools(student_id, self._content, self._learners, cited)
        return self._llm.tool_agent(tools, max_tokens=REPLY_MAX_TOKENS, purpose="chat.tool_agent")

    def _tool_pieces(
        self,
        agent: ToolAgent,
        messages: list[ChatMessage],
        cited: list[Passage],
        history: list[ChatMessage],
        message: str,
    ) -> Iterator[str]:
        """The tool agent's answer. If it fails before saying anything, the pipeline answers instead; if it fails
        mid-way, the best cited excerpt follows what was already sent."""
        has_spoken = False
        try:
            for piece in agent.stream(messages):
                has_spoken = True
                yield piece
        except LlmError as error:
            logger.warning("Tool-calling chat fell back (%s): %s", "mid-answer" if has_spoken else "pipeline", error)
            if has_spoken:
                yield PARAGRAPH_BREAK + _offline_reply(cited)
                return
            prepared = self.prepare(history, message)
            cited[:] = prepared.passages
            yield from self.stream_reply(prepared)

    def _standalone_query(self, history: list[ChatMessage], message: str) -> str:
        """A follow-up ("why?") becomes a self-contained search query; the first message is searched as is."""
        if not history:
            return message
        messages = prompts.render(prompts.QUERY_REWRITE_PROMPT, history=history, message=message)
        try:
            rewritten = self._llm.complete(
                messages, max_tokens=QUERY_REWRITE_MAX_TOKENS, purpose="chat.query_rewrite"
            ).strip()
        except LlmError as error:
            logger.info("Query rewrite fell back to the previous question: %s", error)
            return _retrieval_query(history, message)
        return rewritten or _retrieval_query(history, message)


def _retrieval_query(history: list[ChatMessage], message: str) -> str:
    """Without an LLM: the new message plus the learner's previous one, so "why?" still finds the topic."""
    previous = next((turn["content"] for turn in reversed(history) if turn["role"] == "user"), "")
    return f"{message} {previous}".strip()


def _offline_reply(passages: list[Passage]) -> str:
    if not passages:
        return "I couldn't find that in the sources. Try asking about a system design topic."
    best = passages[0]
    return f"Here is what the sources say ({best.citation}):\n\n> {first_sentences(best.text)} [1]"
