from types import SimpleNamespace
from typing import Any

from app.agents.planner_agent import PlannerAgent
from app.constants.tutoring import PlannerAction

# latency (1) -> caching (2) -> cdn (3)
CONCEPTS = [
    SimpleNamespace(id=1, key="latency", name="Latency"),
    SimpleNamespace(id=2, key="caching", name="Caching"),
    SimpleNamespace(id=3, key="cdn", name="CDN"),
]
EDGES = [
    SimpleNamespace(concept_key="caching", prerequisite_key="latency"),
    SimpleNamespace(concept_key="cdn", prerequisite_key="caching"),
]


class _Learners:
    def __init__(self, mastery: dict[int, float]) -> None:
        self.mastery = mastery

    def mastery_by_concept(self, student_id: int) -> dict[int, float]:
        return self.mastery


class _Curriculum:
    def list_edges(self) -> list[Any]:
        return EDGES

    def list_concepts(self) -> list[Any]:
        return CONCEPTS

    def get_concept(self, concept_id: int) -> Any:
        return CONCEPTS[concept_id - 1]


def _planner(mastery: dict[int, float]) -> PlannerAgent:
    return PlannerAgent(_Learners(mastery), _Curriculum(), mastery_threshold=0.8)  # type: ignore[arg-type]


def _state(**overrides: Any) -> dict[str, Any]:
    return {"student_id": 1, "turn": 0, "turn_budget": 20, **overrides}


def test_new_learner_quizzed_on_root() -> None:
    update = _planner({}).run(_state())  # type: ignore[arg-type]
    assert update["quiz_concept_id"] == 1
    assert update["next_action"] == PlannerAction.PRACTISE


def test_mastered_prereq_advances() -> None:
    update = _planner({1: 0.9}).run(_state())  # type: ignore[arg-type]
    assert update["quiz_concept_id"] == 2


def test_missed_concept_is_taught() -> None:
    update = _planner({}).run(_state(focus_stack=[1], wrong_counts={"1": 1}))  # type: ignore[arg-type]
    assert update["next_action"] == PlannerAction.TEACH


def test_two_misses_reteach() -> None:
    state = _state(focus_stack=[1], wrong_counts={"1": 2}, lesson_counts={"1": 1}, wrong_streak=2)
    assert _planner({}).run(state)["next_action"] == PlannerAction.TEACH  # type: ignore[arg-type]


def test_focus_top_quizzed_first() -> None:
    update = _planner({}).run(_state(focus_stack=[3, 1]))  # type: ignore[arg-type]
    assert update["quiz_concept_id"] == 1


def test_budget_spent_finishes() -> None:
    update = _planner({}).run(_state(turn=20))  # type: ignore[arg-type]
    assert update["next_action"] == PlannerAction.FINISH


def test_all_mastered_finishes() -> None:
    update = _planner({1: 0.9, 2: 0.9, 3: 0.95}).run(_state())  # type: ignore[arg-type]
    assert update["next_action"] == PlannerAction.FINISH
