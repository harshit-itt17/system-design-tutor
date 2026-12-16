"""The curriculum: topic and question states, difficulty, and how the Quizzer grows the question bank."""

from enum import StrEnum


class Origin(StrEnum):
    """Who created a concept, edge or question."""

    SEED = "seed"
    GENERATED = "generated"


class CurriculumStatus(StrEnum):
    """Topics and prerequisite links: retired ones are not used in new quiz sessions."""

    ACTIVE = "active"
    RETIRED = "retired"


class QuestionStatus(StrEnum):
    """Seed questions start approved; generated ones wait for an admin. Only approved questions are asked."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


# --- Question generation by the Quizzer -----------------------------------------------------------------
LOW_QUESTION_BANK = 2
"""When a topic has this many approved questions or fewer left to ask in a session, the Quizzer generates more."""
QUESTIONS_PER_GENERATION = 3
MAX_QUESTIONS_PER_ADMIN_REQUEST = 5
MAX_PENDING_QUESTIONS_PER_CONCEPT = 6
"""Generation pauses for a topic while this many questions already wait for an admin."""
QUESTION_GENERATION_PASSAGES = 3
"""Passages a generated question is grounded in; it must cite one of them."""
EXISTING_STEMS_IN_PROMPT = 12
"""Existing questions shown to the generator so it does not repeat them."""
