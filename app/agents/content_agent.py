"""Content agent: writes lessons and answers learner questions, grounded in cited passages
(tools: search_topic, search_book, get_mastery). Falls back to an extractive lesson when no LLM is available."""

from typing import Any

from app.agents import prompts
from app.agents.base_agent import BaseAgent, tutor_message
from app.agents.teaching_strategies import first_sentences, strategy_for
from app.constants.llm_budgets import LESSON_MAX_TOKENS, SESSION_CHAT_MAX_TOKENS
from app.constants.tutoring import (
    RECENT_TRANSCRIPT_ENTRIES,
    SESSION_CHAT_PASSAGES,
    TRANSCRIPT_ENTRY_PROMPT_CHARS,
    MessageKind,
)
from app.model_factory.llm.base import LanguageModel, LlmError
from app.models.schemas.tutor_schema import ConceptView, Passage
from app.models.state.tutor_state import TutorState
from app.services.content_service import ContentService
from app.services.curriculum_service import CurriculumService
from app.services.learner_service import LearnerService
from app.utils.citations import citation_list, is_grounded, normalize_citations
from app.utils.logger import get_logger

logger = get_logger(__name__)


class ContentAgent(BaseAgent):
    name = "content"

    def __init__(
        self,
        llm: LanguageModel,
        content: ContentService,
        curriculum: CurriculumService,
        learners: LearnerService,
    ) -> None:
        self._llm = llm
        self._content = content
        self._curriculum = curriculum
        self._learners = learners

    def run(self, state: TutorState) -> dict[str, Any]:
        """Teach the concept on top of the focus stack."""
        concept = self._curriculum.get_concept(state["focus_stack"][-1])
        student_id = state["student_id"]
        lesson_counts = dict(state.get("lesson_counts", {}))
        lesson_count = lesson_counts.get(str(concept.id), 0)
        passages = self._content.search_topic(concept)
        lesson_counts[str(concept.id)] = lesson_count + 1  # counted even when not covered, so it is not re-planned
        if not passages:
            return {
                "lesson_counts": lesson_counts,
                "wrong_streak": 0,
                "transcript": [tutor_message(MessageKind.PLAN, not_covered(concept.name), concept_id=concept.id)],
            }
        lesson, used_llm = self._write_lesson(state, concept, passages, lesson_count)
        message = tutor_message(
            MessageKind.LESSON,
            lesson,
            concept_id=concept.id,
            concept_name=concept.name,
            citations=citation_list(passages),
            is_grounded=is_grounded(lesson, passages),
            is_generated=used_llm,
            is_reteach=lesson_count > 0,
        )
        logger.info("Lesson on %s for learner %s (reteach=%s)", concept.key, student_id, lesson_count > 0)
        return {
            "lesson_counts": lesson_counts,
            "wrong_streak": 0,
            "turn": state.get("turn", 0) + 1,
            "transcript": [message],
        }

    def answer_learner(self, state: TutorState, text: str) -> dict[str, Any]:
        """A free-form learner message mid-session, answered from the sources."""
        focus = state.get("focus_stack") or []
        concept = self._curriculum.get_concept(focus[-1]) if focus else None
        query = f"{text} {concept.name if concept else ''}".strip()
        passages = self._content.search_book(query, limit=SESSION_CHAT_PASSAGES)
        learner = {"role": "learner", "kind": MessageKind.CHAT.value, "content": text, "details": {}}
        if not passages:
            reply = not_covered(concept.name if concept else "that")
            return {"transcript": [learner, tutor_message(MessageKind.CHAT, reply)], "learner_input": None}
        messages = prompts.render(
            prompts.SESSION_CHAT_PROMPT,
            concept_name=concept.name if concept else "general system design",
            recent=_recent_conversation(state),
            message=text,
            passages=prompts.format_passages(passages),
        )
        try:
            reply = normalize_citations(
                self._llm.complete(messages, max_tokens=SESSION_CHAT_MAX_TOKENS, purpose="content.session_chat")
            )
        except LlmError as error:
            logger.warning("Chat reply fell back to sources: %s", error)
            reply = _offline_answer(passages)
        if not reply.strip():
            logger.warning("Chat reply came back empty from the LLM; answering from sources")
            reply = _offline_answer(passages)
        tutor = tutor_message(MessageKind.CHAT, reply, citations=citation_list(passages))
        return {"transcript": [learner, tutor], "learner_input": None}

    def _write_lesson(
        self, state: TutorState, concept: ConceptView, passages: list[Passage], lesson_count: int
    ) -> tuple[str, bool]:
        student = self._learners.get_student(state["student_id"])
        strategy = strategy_for(student.teaching_style)
        mastery = self._learners.mastery_by_concept(student.id).get(concept.id, 0.0)
        last_grade = state.get("last_grade") or {}
        misconception = last_grade.get("misconception") if lesson_count > 0 else None
        messages = prompts.render(
            prompts.LESSON_PROMPT,
            concept_name=concept.name,
            concept_description=concept.description,
            mastery=mastery,
            lesson_count=lesson_count,
            misconception_note=prompts.RETEACH_NOTE_PROMPT.format(misconception=misconception) if misconception else "",
            style_instructions=strategy.instructions(),
            passages=prompts.format_passages(passages),
        )
        try:
            lesson = normalize_citations(
                self._llm.complete(messages, max_tokens=LESSON_MAX_TOKENS, purpose="content.lesson")
            )
            if lesson.strip():
                return lesson, True
            logger.warning("Lesson on %s came back empty from the LLM; using extractive mode", concept.key)
        except LlmError as error:
            logger.warning("Lesson fell back to extractive mode: %s", error)
        return strategy.offline_lesson(concept, passages), False


def _recent_conversation(state: TutorState) -> str:
    entries = [e for e in state.get("transcript", []) if e["kind"] in ("chat", "lesson", "question", "feedback")]
    lines = [
        f"{e['role']}: {e['content'][:TRANSCRIPT_ENTRY_PROMPT_CHARS]}" for e in entries[-RECENT_TRANSCRIPT_ENTRIES:]
    ]
    return "\n".join(lines) or "(start of session)"


def _offline_answer(passages: list[Passage]) -> str:
    if not passages:
        return "I couldn't find that in the sources. Let's keep going with the current topic."
    best = passages[0]
    return f"Here is what the sources say ({best.citation}):\n\n> {first_sentences(best.text)} [1]"


def not_covered(topic: str) -> str:
    """Said instead of a lesson or an answer when no passage in the library matches: never a guess."""
    return f"**{topic}** isn't covered by the books in the library yet, so I can't teach it from a source."
