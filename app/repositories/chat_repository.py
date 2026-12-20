"""Chat conversations and their messages."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants.chat import CONVERSATIONS_LIST_LIMIT
from app.models.db import ChatConversation, ChatMessage


class ChatRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_conversation(self, conversation: ChatConversation) -> ChatConversation:
        self._session.add(conversation)
        self._session.flush()
        return conversation

    def get_conversation(self, conversation_id: int) -> ChatConversation | None:
        return self._session.get(ChatConversation, conversation_id)

    def list_conversations(self, student_id: int, limit: int = CONVERSATIONS_LIST_LIMIT) -> Sequence[ChatConversation]:
        return self._session.scalars(
            select(ChatConversation)
            .where(ChatConversation.student_id == student_id)
            .order_by(ChatConversation.updated_at.desc())
            .limit(limit)
        ).all()

    def add_message(self, message: ChatMessage) -> ChatMessage:
        self._session.add(message)
        self._session.flush()
        return message

    def messages(self, conversation_id: int) -> Sequence[ChatMessage]:
        return self._session.scalars(
            select(ChatMessage).where(ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.id)
        ).all()

    def recent_messages(self, conversation_id: int, limit: int) -> list[ChatMessage]:
        """The last `limit` messages, oldest first."""
        newest_first = self._session.scalars(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation_id)
            .order_by(ChatMessage.id.desc())
            .limit(limit)
        ).all()
        return list(reversed(newest_first))

    def touch_conversation(self, conversation: ChatConversation) -> None:
        """Move the conversation to the top of the list."""
        conversation.updated_at = func.now()
