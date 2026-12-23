"""The Quizzer grows the question bank: generated questions are pending until an admin approves them."""

import itertools
import json
import re
from collections.abc import Iterator
from typing import Any

import pytest

from app.agents.quizzer_agent import QuizzerAgent
from app.constants.curriculum import Difficulty, Origin, QuestionStatus
from app.core.background import InlineQueue
from app.core.container import Container
from app.model_factory.llm.base import ChatMessage
from app.model_factory.llm.offline_llm import OfflineLlm
from tests.fakes import ScriptedLlm

pytestmark = pytest.mark.integration

_QUESTION_NUMBERS = itertools.count(1)


class _RecordingQueue:
    def __init__(self) -> None:
        self.keys: list[str] = []

    def submit(self, key: str, job: Any) -> bool:
        self.keys.append(key)
        return True

    def shutdown(self) -> None:
        """Nothing to stop."""


def _question_writer(evidence: str = "first allowed id") -> ScriptedLlm:
    """Answers each generation prompt with a new, valid question citing a passage it was given."""
    numbers = _QUESTION_NUMBERS  # shared, so no two tests write the same stem (a repeat would be refused)

    def reply(messages: list[ChatMessage]) -> str:
        prompt = str(messages[-1]["content"])
        allowed = re.search(r"Allowed ids: ([\d, ]+)", prompt)
        assert allowed is not None
        chunk_id = int(allowed.group(1).split(",")[0]) if evidence == "first allowed id" else 999_999
        number = next(numbers)
        return json.dumps(
            {
                "stem": f"Generated question {number}: what does a cache-aside read do on a miss?",
                "options": [
                    {"text": f"Load from the database and fill the cache ({number})"},
                    {"text": "Return an error", "misconception": "Thinks a miss is a failure"},
                    {"text": "Wait for the cache to load itself", "misconception": "Thinks the cache reads storage"},
                    {"text": "Serve stale data", "misconception": "Confuses a miss with staleness"},
                ],
                "correct_index": 0,
                "explanation": "In cache-aside the application loads the entry and writes it to the cache.",
                "difficulty": "medium",
                "evidence_chunk_id": chunk_id,
            }
        )

    return ScriptedLlm(reply)


def _quizzer(container: Container, llm: Any, queue: Any = None) -> QuizzerAgent:
    return QuizzerAgent(
        container.questions, container.learners, container.curriculum, llm, container.content, queue or InlineQueue()
    )


@pytest.fixture
def caching_id(container: Container) -> Iterator[int]:
    concept = container.curriculum.get_concept_by_key("caching")
    assert concept is not None
    yield concept.id
    for question, origin, _, _ in container.questions.list_with_status():  # generated questions never leak
        if origin == Origin.GENERATED:
            container.questions.set_status(question.id, QuestionStatus.REJECTED)


def _generated(container: Container, status: QuestionStatus) -> list[Any]:
    return [
        question
        for question, origin, state, _ in container.questions.list_with_status(status)
        if origin == Origin.GENERATED and state == status
    ]


def test_generated_questions_pending(container: Container, caching_id: int) -> None:
    created = _quizzer(container, _question_writer()).generate_questions(caching_id, 2)

    pending = _generated(container, QuestionStatus.PENDING)
    assert created == 2 and len(pending) == 2
    assert all(q.difficulty == Difficulty.MEDIUM and q.citation for q in pending)


def test_only_approved_questions_asked(container: Container, caching_id: int) -> None:
    _quizzer(container, _question_writer()).generate_questions(caching_id, 1)
    question = _generated(container, QuestionStatus.PENDING)[0]
    approved_ids = {q.id for q in container.questions.list_questions(caching_id)}
    assert question.id not in approved_ids

    container.questions.set_status(question.id, QuestionStatus.APPROVED)
    assert question.id in {q.id for q in container.questions.list_questions(caching_id)}

    container.questions.set_status(question.id, QuestionStatus.REJECTED)  # an approved question can be rejected later
    assert question.id not in {q.id for q in container.questions.list_questions(caching_id)}


def test_unknown_citation_dropped(container: Container, caching_id: int) -> None:
    created = _quizzer(container, _question_writer(evidence="unknown")).generate_questions(caching_id, 1)
    assert created == 0 and _generated(container, QuestionStatus.PENDING) == []


def test_offline_generates_nothing(container: Container, caching_id: int) -> None:
    assert _quizzer(container, OfflineLlm()).generate_questions(caching_id, 2) == 0


def test_low_bank_queues_generation(container: Container, caching_id: int) -> None:
    queue = _RecordingQueue()
    student = container.learners.create_student("Bank checker")
    approved = [q.id for q in container.questions.list_questions(caching_id)]
    state = {
        "student_id": student.id,
        "session_id": "bank-check",
        "quiz_concept_id": caching_id,
        "asked_question_ids": approved[:-1],  # one approved question left to ask
    }
    update = _quizzer(container, OfflineLlm(), queue).run(state)  # type: ignore[arg-type]

    assert update["current_question"] is not None
    assert queue.keys == [f"questions:{caching_id}"]
