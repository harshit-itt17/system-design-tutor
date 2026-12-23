from typing import Any

from app.agents.diagnoser_agent import DiagnoserAgent
from app.models.schemas.tutor_schema import ConceptView

# replication (3) needs latency (1) and caching (2)
CONCEPTS = {
    1: ConceptView(id=1, key="latency", name="Latency", description="", level=1),
    2: ConceptView(id=2, key="caching", name="Caching", description="", level=1),
    3: ConceptView(id=3, key="replication", name="Replication", description="", level=2),
}
PREREQUISITES = {3: [CONCEPTS[1], CONCEPTS[2]], 1: [], 2: []}


class _Curriculum:
    def get_prerequisites(self, concept_id: int) -> list[ConceptView]:
        return PREREQUISITES[concept_id]

    def get_concept(self, concept_id: int) -> ConceptView:
        return CONCEPTS[concept_id]


class _Learners:
    def __init__(self, mastery: dict[int, float]) -> None:
        self.mastery = mastery

    def mastery_by_concept(self, student_id: int) -> dict[int, float]:
        return self.mastery


def _diagnoser(mastery: dict[int, float]) -> DiagnoserAgent:
    return DiagnoserAgent(_Curriculum(), _Learners(mastery))  # type: ignore[arg-type]


def _wrong_answer_on_replication() -> dict[str, Any]:
    return {"student_id": 1, "last_grade": {"concept_id": 3, "is_correct": False}}


def test_known_prerequisite_skipped() -> None:
    update = _diagnoser({1: 0.96, 2: 0.2}).run(_wrong_answer_on_replication())  # type: ignore[arg-type]

    assert update["is_probe"] is True
    assert update["quiz_concept_id"] == 2


def test_all_known_ends_diagnosis() -> None:
    update = _diagnoser({1: 0.96, 2: 0.95}).run(_wrong_answer_on_replication())  # type: ignore[arg-type]

    assert update["is_probe"] is False
    assert update["root_gap_ids"] == [3]
    assert "transcript" not in update


def test_correct_probe_moves_on() -> None:
    diagnosis = {"origin_concept_id": 3, "focus_concept_id": 3, "probing_concept_id": 1}
    state = {
        "student_id": 1,
        "is_probe": True,
        "diagnosis": diagnosis,
        "last_grade": {"concept_id": 1, "is_correct": True},
    }

    update = _diagnoser({}).run(state)  # type: ignore[arg-type]

    assert update["quiz_concept_id"] == 2
    assert update["diagnosis"]["cleared_concept_ids"] == [1]
