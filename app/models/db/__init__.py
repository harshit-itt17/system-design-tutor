"""Import every model so Base.metadata knows all tables (create_schema relies on this)."""

from app.models.db.book import Book
from app.models.db.chat import ChatConversation, ChatMessage
from app.models.db.concept import Concept, ConceptPrerequisite
from app.models.db.content_chunk import ContentChunk
from app.models.db.learning import Attempt, ConversationMessage, Mastery, QuizSession
from app.models.db.question import Question
from app.models.db.student import Student

__all__ = [
    "Attempt",
    "Book",
    "ChatConversation",
    "ChatMessage",
    "Concept",
    "ConceptPrerequisite",
    "ContentChunk",
    "ConversationMessage",
    "Mastery",
    "Question",
    "QuizSession",
    "Student",
]
