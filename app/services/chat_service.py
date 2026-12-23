"""Open-ended chat with the tutor: conversations that never end, each message answered from the sources.

The database transaction is never held open while the LLM is answering: history is read in one
unit of work, the agent replies, and both messages are stored in a second one.
"""

from collections.abc import Iterator

from app.agents.chat_agent import ChatAgent, ChatReply
from app.constants.chat import HISTORY_MESSAGES, NEW_CONVERSATION_TITLE, TITLE_MAX_CHARS
from app.core.database import Database
from app.core.exceptions import NotFoundError
from app.model_factory.llm.base import ChatMessage as LlmMessage
from app.models.db import ChatConversation, ChatMessage
from app.models.schemas.chat_schema import ChatMessageView, ChatStreamEvent, ConversationSummary, ConversationView
from app.repositories.chat_repository import ChatRepository
from app.services.learner_service import LearnerService
from app.utils.citations import citation_list

_LLM_ROLES = {"learner": "user", "tutor": "assistant"}


class ChatService:
    def __init__(self, database: Database, learners: LearnerService, agent: ChatAgent) -> None:
        self._database = database
        self._learners = learners
        self._agent = agent

    def list_conversations(self, student_id: int) -> list[ConversationSummary]:
        with self._database.session() as session:
            conversations = ChatRepository(session).list_conversations(student_id)
            return [ConversationSummary.model_validate(c, from_attributes=True) for c in conversations]

    def start_conversation(self, student_id: int) -> ConversationView:
        self._learners.get_student(student_id)  # 404 for an unknown learner
        with self._database.session() as session:
            conversation = ChatRepository(session).add_conversation(
                ChatConversation(student_id=student_id, title=NEW_CONVERSATION_TITLE)
            )
            session.refresh(conversation)
            return _conversation_view(conversation, [])

    def get_conversation(self, conversation_id: int, student_id: int) -> ConversationView:
        with self._database.session() as session:
            repository = ChatRepository(session)
            conversation = _owned_conversation(repository, conversation_id, student_id)
            return _conversation_view(conversation, list(repository.messages(conversation_id)))

    def send_message(self, conversation_id: int, student_id: int, text: str) -> ConversationView:
        reply = self._agent.reply(student_id, self._history(conversation_id, student_id), text)
        return self._store_exchange(conversation_id, student_id, text, reply)

    def start_stream(self, conversation_id: int, student_id: int, text: str) -> Iterator[ChatStreamEvent]:
        """Check access and prepare the answer now (so errors are ordinary HTTP errors), then stream it.

        The learner's message and the full reply are stored together when the stream ends.
        """
        stream = self._agent.start(student_id, self._history(conversation_id, student_id), text)

        def events() -> Iterator[ChatStreamEvent]:
            pieces = []
            for piece in stream.pieces:
                pieces.append(piece)
                yield ChatStreamEvent(event="token", text=piece)
            reply = stream.finish("".join(pieces))
            conversation = self._store_exchange(conversation_id, student_id, text, reply)
            yield ChatStreamEvent(event="done", conversation=conversation)

        return events()

    def _history(self, conversation_id: int, student_id: int) -> list[LlmMessage]:
        with self._database.session() as session:
            repository = ChatRepository(session)
            _owned_conversation(repository, conversation_id, student_id)
            return [
                {"role": _LLM_ROLES[m.role], "content": m.content}
                for m in repository.recent_messages(conversation_id, HISTORY_MESSAGES)
            ]

    def _store_exchange(self, conversation_id: int, student_id: int, text: str, reply: ChatReply) -> ConversationView:
        with self._database.session() as session:
            repository = ChatRepository(session)
            conversation = _owned_conversation(repository, conversation_id, student_id)
            if conversation.title == NEW_CONVERSATION_TITLE:
                conversation.title = conversation_title(text)
            repository.add_message(ChatMessage(conversation_id=conversation_id, role="learner", content=text))
            repository.add_message(
                ChatMessage(
                    conversation_id=conversation_id,
                    role="tutor",
                    content=reply.text,
                    citations=citation_list(reply.passages),
                    is_grounded=reply.is_grounded,
                )
            )
            repository.touch_conversation(conversation)
            session.flush()
            session.refresh(conversation)
            return _conversation_view(conversation, list(repository.messages(conversation_id)))


def _owned_conversation(repository: ChatRepository, conversation_id: int, student_id: int) -> ChatConversation:
    """Another learner's conversation is reported as missing, never as forbidden (no id probing)."""
    conversation = repository.get_conversation(conversation_id)
    if conversation is None or conversation.student_id != student_id:
        raise NotFoundError("Conversation not found")
    return conversation


def _conversation_view(conversation: ChatConversation, messages: list[ChatMessage]) -> ConversationView:
    return ConversationView(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=[ChatMessageView.model_validate(m, from_attributes=True) for m in messages],
    )


def conversation_title(first_message: str) -> str:
    """The first message as a title, cut at a word boundary with an ellipsis when it is too long."""
    text = " ".join(first_message.split())
    if len(text) <= TITLE_MAX_CHARS:
        return text
    return text[: TITLE_MAX_CHARS - 1].rsplit(" ", 1)[0].rstrip(" ,.;:-") + "…"
