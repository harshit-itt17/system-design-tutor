"""Quizzer: picks an approved bank question, grades the answer (deterministically: the chosen option against the
stored key) and updates mastery, and keeps the question bank topped up
(tools: fetch_questions, grade_answer, log_attempt, update_mastery, generate_questions).

When a topic runs low on approved questions, the Quizzer writes new ones from retrieved passages in the background.
They are stored as pending and are never asked until an admin approves them.
"""

from typing import Any

from app.agents import prompts
from app.agents.base_agent import BaseAgent, tutor_message
from app.constants.curriculum import (
    EXISTING_STEMS_IN_PROMPT,
    LOW_QUESTION_BANK,
    MAX_PENDING_QUESTIONS_PER_CONCEPT,
    QUESTION_GENERATION_PASSAGES,
    QUESTIONS_PER_GENERATION,
)
from app.constants.tutoring import MAX_QUESTIONS_PER_CONCEPT, OPTIONS_PER_QUESTION, MessageKind
from app.core.background import TaskQueue
from app.model_factory.llm.base import LanguageModel, LlmError
from app.models.schemas.tutor_schema import ConceptView, Passage, QuestionDraft, QuestionView
from app.models.state.tutor_state import TutorState
from app.services.content_service import ContentService
from app.services.curriculum_service import CurriculumService
from app.services.learner_service import LearnerService
from app.services.question_service import QuestionService
from app.utils.logger import get_logger

logger = get_logger(__name__)

_OPTION_LABELS = "ABCD"


class QuizzerAgent(BaseAgent):
    name = "quizzer"

    def __init__(
        self,
        questions: QuestionService,
        learners: LearnerService,
        curriculum: CurriculumService,
        llm: LanguageModel,
        content: ContentService,
        generation_queue: TaskQueue,
    ) -> None:
        self._questions = questions
        self._learners = learners
        self._curriculum = curriculum
        self._llm = llm
        self._content = content
        self._generation_queue = generation_queue

    def run(self, state: TutorState) -> dict[str, Any]:
        """Ask a question on `quiz_concept_id` (a regular question or a diagnostic probe)."""
        concept = self._curriculum.get_concept(state["quiz_concept_id"])  # type: ignore[arg-type]
        question = self._choose_question(state, concept)
        counts = dict(state.get("question_counts", {}))
        asked = [*state.get("asked_question_ids", []), *([question.id] if question else [])]
        self._top_up_bank(concept.id, asked)
        if question is None:
            counts[str(concept.id)] = MAX_QUESTIONS_PER_CONCEPT  # nothing left to ask: the Planner moves on
            note = f"I have no approved questions on **{concept.name}** yet, so let's move on."
            return {
                "current_question": None,
                "question_counts": counts,
                "transcript": [tutor_message(MessageKind.PLAN, note)],
            }

        counts[str(concept.id)] = counts.get(str(concept.id), 0) + 1
        message = tutor_message(
            MessageKind.QUESTION,
            question.stem,
            question_id=question.id,
            concept_id=concept.id,
            concept_name=concept.name,
            options=[option.text for option in question.options],
            difficulty=question.difficulty.value,
            is_probe=bool(state.get("is_probe")),
        )
        return {
            "current_question": question.model_dump(mode="json"),
            "asked_question_ids": asked,
            "question_counts": counts,
            "transcript": [message],
        }

    def grade(self, state: TutorState, selected_index: int) -> dict[str, Any]:
        question = QuestionView.model_validate(state["current_question"])
        result = self._learners.grade_and_record(state["student_id"], question, selected_index, state["session_id"])
        is_probe = bool(state.get("is_probe"))
        wrong_counts = dict(state.get("wrong_counts", {}))
        if not result.is_correct:
            wrong_counts[str(question.concept_id)] = wrong_counts.get(str(question.concept_id), 0) + 1
        wrong_streak = state.get("wrong_streak", 0)
        if not is_probe:
            wrong_streak = 0 if result.is_correct else wrong_streak + 1
        learner = {
            "role": "learner",
            "kind": MessageKind.CHAT.value,
            "content": f"{_OPTION_LABELS[selected_index]}. {question.options[selected_index].text}",
            "details": {"is_answer": True},
        }
        feedback = tutor_message(
            MessageKind.FEEDBACK,
            _feedback_text(question, result.is_correct, result.misconception),
            is_correct=result.is_correct,
            correct_index=result.correct_index,
            mastery_after=result.mastery_after,
            concept_id=question.concept_id,
            citation=question.citation,
        )
        return {
            "last_grade": result.model_dump(),
            "current_question": None,
            "learner_input": None,
            "wrong_streak": wrong_streak,
            "wrong_counts": wrong_counts,
            "turn": state.get("turn", 0) + 1,
            "transcript": [learner, feedback],
        }

    def _choose_question(self, state: TutorState, concept: ConceptView) -> QuestionView | None:
        asked = state.get("asked_question_ids", [])
        found = self._questions.fetch_question(concept.id, state["student_id"], exclude_ids=asked)
        if found is not None:
            return found[0]  # unseen in this session; seen least overall
        repeat = self._questions.fetch_question(concept.id, state["student_id"])
        return repeat[0] if repeat else None

    # --- growing the question bank ---

    def request_questions(self, concept_id: int, count: int) -> bool:
        """Queue `count` new questions for the topic. False if a request for it is already waiting."""
        return self._generation_queue.submit(
            f"questions:{concept_id}", lambda: self.generate_questions(concept_id, count)
        )

    def generate_questions(self, concept_id: int, count: int) -> int:
        """Write up to `count` questions from retrieved passages and store them as pending. Returns how many."""
        concept = self._curriculum.get_concept(concept_id)
        passages = self._content.search_topic(concept, limit=QUESTION_GENERATION_PASSAGES)
        if not passages:
            logger.info("No questions generated for %s: the library does not cover it", concept.key)
            return 0
        evidence_by_id = {passage.chunk_id: passage for passage in passages}
        prerequisite_keys = {p.key for p in self._curriculum.get_prerequisites(concept_id)}
        created = 0
        for _ in range(count):
            try:
                draft = self._draft_question(concept, passages, prerequisite_keys)
            except LlmError as error:
                logger.info("Question generation for %s stopped: %s", concept.key, error)
                break
            evidence = evidence_by_id.get(draft.evidence_chunk_id)
            if evidence is None:
                logger.info("Generated question for %s cites a passage it was not given; dropped", concept.key)
                continue
            if self._questions.add_generated(
                concept_id, _known_prerequisites_only(draft, prerequisite_keys), evidence.citation
            ):
                created += 1
        logger.info("Generated %d question(s) for %s, waiting for review", created, concept.key)
        return created

    def _draft_question(
        self, concept: ConceptView, passages: list[Passage], prerequisite_keys: set[str]
    ) -> QuestionDraft:
        existing = [q.stem for q in self._questions.list_questions(concept.id, status=None)][:EXISTING_STEMS_IN_PROMPT]
        messages = prompts.render(
            prompts.QUESTION_PROMPT,
            concept_name=concept.name,
            concept_description=concept.description,
            options_per_question=OPTIONS_PER_QUESTION,
            prerequisite_keys=", ".join(sorted(prerequisite_keys)) or "none",
            chunk_ids=", ".join(str(p.chunk_id) for p in passages),
            existing_stems="; ".join(existing) or "none",
            passages=prompts.format_passages(passages),
        )
        return self._llm.complete_structured(messages, QuestionDraft, purpose="quizzer.question")

    def _top_up_bank(self, concept_id: int, asked_ids: list[int]) -> None:
        """Generate more questions when few approved ones are left to ask, unless enough already await review."""
        if self._questions.approved_left(concept_id, asked_ids) > LOW_QUESTION_BANK:
            return
        if self._questions.pending_count(concept_id) >= MAX_PENDING_QUESTIONS_PER_CONCEPT:
            return
        self.request_questions(concept_id, QUESTIONS_PER_GENERATION)


def _known_prerequisites_only(draft: QuestionDraft, prerequisite_keys: set[str]) -> QuestionDraft:
    """The Diagnoser follows signals_concept_key, so a key that is not a real prerequisite is dropped."""
    options = [
        (
            option
            if option.signals_concept_key in prerequisite_keys
            else option.model_copy(update={"signals_concept_key": None})
        )
        for option in draft.options
    ]
    return draft.model_copy(update={"options": options})


def _feedback_text(question: QuestionView, is_correct: bool, misconception: str | None) -> str:
    if is_correct:
        return f"**Correct.** {question.explanation}"
    answer = f"{_OPTION_LABELS[question.correct_index]}. {question.options[question.correct_index].text.rstrip('.')}"
    text = f"**Not quite.** The answer is *{answer}*. {question.explanation}"
    if misconception:
        text += f"\n\n_Your choice suggests this misconception: {misconception}_"
    return text
