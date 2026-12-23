"""Planner: decides the next step — teach a concept, practise it, or finish the session.

A deterministic policy over mastery and the prerequisite graph, so every path is testable:
work on the top of the focus stack until it is mastered (or its question budget is spent),
then advance to the next "frontier" concept whose prerequisites are all mastered.
A new concept starts with a question, not a lesson, so learners are not taught what they know.
"""

from typing import Any

from app.agents.base_agent import BaseAgent, tutor_message
from app.constants.tutoring import (
    MAX_LESSONS_PER_CONCEPT,
    MAX_QUESTIONS_PER_CONCEPT,
    RETEACH_AFTER_WRONG,
    MessageKind,
    PlannerAction,
)
from app.models.state.tutor_state import TutorState
from app.services.curriculum_service import CurriculumService
from app.services.learner_service import LearnerService


class PlannerAgent(BaseAgent):
    name = "planner"

    def __init__(self, learners: LearnerService, curriculum: CurriculumService, mastery_threshold: float) -> None:
        self._learners = learners
        self._curriculum = curriculum
        self._threshold = mastery_threshold

    def run(self, state: TutorState) -> dict[str, Any]:
        if state.get("turn", 0) >= state["turn_budget"]:
            return self._finish("That's the end of this session's turn budget. Great work today!")

        mastery = self._learners.mastery_by_concept(state["student_id"])
        question_counts = state.get("question_counts", {})
        stack = [
            concept_id
            for concept_id in state.get("focus_stack", [])
            if mastery.get(concept_id, 0.0) < self._threshold
            and question_counts.get(str(concept_id), 0) < MAX_QUESTIONS_PER_CONCEPT
        ]
        messages = []
        if not stack:
            next_concept = self._next_frontier_concept(mastery, question_counts)
            if next_concept is None:
                return self._finish("You have mastered every concept available to you right now. Excellent!")
            stack = [next_concept]
            name = self._curriculum.get_concept(next_concept).name
            messages.append(tutor_message(MessageKind.PLAN, _topic_intro(state, name), concept_id=next_concept))

        focus = stack[-1]
        action = self._choose_action(state, focus)
        return {
            "focus_stack": stack,
            "next_action": action.value,
            "quiz_concept_id": focus,
            "is_probe": False,
            "transcript": messages,
        }

    @staticmethod
    def _choose_action(state: TutorState, concept_id: int) -> PlannerAction:
        """Check first, teach on evidence: a concept is practised until the learner gets it wrong,
        taught once they have, and retaught after repeated misses."""
        lessons = state.get("lesson_counts", {}).get(str(concept_id), 0)
        misses = state.get("wrong_counts", {}).get(str(concept_id), 0)
        if misses > 0 and lessons == 0:
            return PlannerAction.TEACH
        if state.get("wrong_streak", 0) >= RETEACH_AFTER_WRONG and 0 < lessons < MAX_LESSONS_PER_CONCEPT:
            return PlannerAction.TEACH
        return PlannerAction.PRACTISE

    def _next_frontier_concept(self, mastery: dict[int, float], question_counts: dict[str, int]) -> int | None:
        """Lowest-level unmastered concept whose prerequisites are all mastered."""
        prerequisites: dict[str, list[str]] = {}
        for edge in self._curriculum.list_edges():
            prerequisites.setdefault(edge.concept_key, []).append(edge.prerequisite_key)
        concepts = self._curriculum.list_concepts()
        ids_by_key = {concept.key: concept.id for concept in concepts}
        for concept in concepts:  # already ordered by level, then name
            if mastery.get(concept.id, 0.0) >= self._threshold:
                continue
            if question_counts.get(str(concept.id), 0) >= MAX_QUESTIONS_PER_CONCEPT:
                continue  # spent this session; come back to it next time
            required = prerequisites.get(concept.key, [])
            if all(mastery.get(ids_by_key[key], 0.0) >= self._threshold for key in required if key in ids_by_key):
                return concept.id
        return None

    @staticmethod
    def _finish(message: str) -> dict[str, Any]:
        return {"next_action": PlannerAction.FINISH.value, "transcript": [tutor_message(MessageKind.PLAN, message)]}


def _topic_intro(state: TutorState, concept_name: str) -> str:
    """The first topic of a session is introduced as a start, later ones as what comes next."""
    if state.get("turn", 0) == 0:
        return f"Let's get started with your first topic: **{concept_name}**."
    return f"Next up: **{concept_name}**."
