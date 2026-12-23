"""Quiz sessions and their long-term conversation history."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constants.tutoring import SESSIONS_LIST_LIMIT
from app.models.db import ConversationMessage, QuizSession


class SessionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, quiz_session: QuizSession) -> QuizSession:
        self._session.add(quiz_session)
        self._session.flush()
        return quiz_session

    def get(self, session_id: str) -> QuizSession | None:
        return self._session.get(QuizSession, session_id)

    def list_for_student(self, student_id: int, limit: int = SESSIONS_LIST_LIMIT) -> Sequence[QuizSession]:
        query = (
            select(QuizSession)
            .where(QuizSession.student_id == student_id)
            .order_by(QuizSession.started_at.desc())
            .limit(limit)
        )
        return self._session.scalars(query).all()

    def add_messages(self, messages: Sequence[ConversationMessage]) -> None:
        self._session.add_all(messages)

    def messages(self, session_id: str) -> Sequence[ConversationMessage]:
        return self._session.scalars(
            select(ConversationMessage)
            .where(ConversationMessage.session_id == session_id)
            .order_by(ConversationMessage.id)
        ).all()
