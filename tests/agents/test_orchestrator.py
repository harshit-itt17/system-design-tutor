import pytest

from app.agents import orchestrator as o
from app.agents.orchestrator import Orchestrator


@pytest.mark.parametrize(("action", "expected"), [("finish", o.WRAP_UP), ("teach", o.CONTENT), ("practise", o.QUIZZER)])
def test_planner_action_picks_agent(action: str, expected: str) -> None:
    assert Orchestrator.route_after_planner({"next_action": action}) == expected


@pytest.mark.parametrize(
    ("learner_input", "expected"),
    [({"type": "answer"}, o.GRADE), ({"type": "message"}, o.CHAT), ({"type": "end"}, o.WRAP_UP), (None, o.WRAP_UP)],
)
def test_route_learner_input(learner_input: dict | None, expected: str) -> None:
    assert Orchestrator.route_learner_input({"learner_input": learner_input}) == expected


def test_wrong_answer_to_diagnoser() -> None:
    assert Orchestrator.route_after_grade({"last_grade": {"is_correct": False}}) == o.DIAGNOSER


def test_correct_answer_to_planner() -> None:
    assert Orchestrator.route_after_grade({"last_grade": {"is_correct": True}, "is_probe": False}) == o.PLANNER


def test_probe_answer_to_diagnoser() -> None:
    assert Orchestrator.route_after_grade({"last_grade": {"is_correct": True}, "is_probe": True}) == o.DIAGNOSER


def test_no_question_to_planner() -> None:
    assert Orchestrator.route_after_quizzer({"current_question": None}) == o.PLANNER
