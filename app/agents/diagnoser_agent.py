"""Diagnoser: after a wrong answer, walks down the prerequisite graph with probe questions until it
finds the deepest concept the learner is missing — the root gap (tools: get_prerequisites, get_mastery).
"""

from typing import Any

from app.agents.base_agent import BaseAgent, tutor_message
from app.constants.tutoring import PROBE_SKIP_CONFIDENCE, MessageKind
from app.models.schemas.tutor_schema import ConceptView
from app.models.state.tutor_state import Diagnosis, TutorState
from app.services.curriculum_service import CurriculumService
from app.services.learner_service import LearnerService


class DiagnoserAgent(BaseAgent):
    name = "diagnoser"

    def __init__(self, curriculum: CurriculumService, learners: LearnerService) -> None:
        self._curriculum = curriculum
        self._learners = learners

    def run(self, state: TutorState) -> dict[str, Any]:
        grade = state["last_grade"] or {}
        diagnosis = self._update_diagnosis(state, grade)
        mastery = self._learners.mastery_by_concept(state["student_id"])
        candidate = self._next_probe(diagnosis, mastery)
        if candidate is not None:
            diagnosis.probing_concept_id = candidate.id
            return {"diagnosis": diagnosis.model_dump(), "quiz_concept_id": candidate.id, "is_probe": True}
        return self._conclude(state, diagnosis)

    def _update_diagnosis(self, state: TutorState, grade: dict[str, Any]) -> Diagnosis:
        if not state.get("is_probe") or not state.get("diagnosis"):
            # A wrong answer on the concept being taught starts a fresh diagnosis.
            return Diagnosis(
                origin_concept_id=grade["concept_id"],
                focus_concept_id=grade["concept_id"],
                hint_concept_key=grade.get("signals_concept_key"),
            )
        diagnosis = Diagnosis.model_validate(state["diagnosis"])
        probed = diagnosis.probing_concept_id
        diagnosis.probing_concept_id = None
        if probed is None:
            return diagnosis
        if grade["is_correct"]:
            diagnosis.cleared_concept_ids.append(probed)
        else:
            # The gap is at or below the probed concept: keep walking down from there.
            diagnosis.focus_concept_id = probed
            diagnosis.hint_concept_key = grade.get("signals_concept_key")
        return diagnosis

    def _next_probe(self, diagnosis: Diagnosis, mastery: dict[int, float]) -> ConceptView | None:
        """A not-yet-cleared, not firmly known prerequisite of the focus: hinted one first, then the weakest."""
        candidates = [
            concept
            for concept in self._curriculum.get_prerequisites(diagnosis.focus_concept_id)
            if concept.id not in diagnosis.cleared_concept_ids and mastery.get(concept.id, 0.0) < PROBE_SKIP_CONFIDENCE
        ]
        candidates.sort(key=lambda c: (c.key != diagnosis.hint_concept_key, mastery.get(c.id, 0.0), c.level))
        return candidates[0] if candidates else None

    def _conclude(self, state: TutorState, diagnosis: Diagnosis) -> dict[str, Any]:
        root_gap = diagnosis.focus_concept_id
        origin = self._curriculum.get_concept(diagnosis.origin_concept_id)
        update: dict[str, Any] = {"diagnosis": None, "is_probe": False, "root_gap_ids": [root_gap]}
        if root_gap == origin.id:
            return update  # prerequisites look solid: the Planner keeps working on the concept itself

        gap = self._curriculum.get_concept(root_gap)
        message = tutor_message(
            MessageKind.DIAGNOSIS,
            f"Your answers suggest the real gap is **{gap.name}**, which **{origin.name}** builds on. "
            "Let's strengthen that first, then come back.",
            origin_concept_id=origin.id,
            root_gap_concept_id=gap.id,
        )
        stack = [c for c in state.get("focus_stack", []) if c != gap.id] + [gap.id]
        return {**update, "focus_stack": stack, "wrong_streak": 0, "transcript": [message]}
