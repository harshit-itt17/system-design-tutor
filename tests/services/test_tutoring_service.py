"""A whole tutoring session through the LangGraph graph against a real database."""

import pytest

from app.core.container import Container
from app.core.exceptions import NotFoundError

pytestmark = pytest.mark.integration


def _kinds(view) -> list[str]:  # type: ignore[no-untyped-def]
    return [entry.kind for entry in view.transcript]


def _answer(container: Container, view, correct: bool):  # type: ignore[no-untyped-def]
    question = view.pending_question
    key = container.questions.get_question(question.id).correct_index
    choice = key if correct else (key + 1) % 4
    return container.tutoring.submit_answer(view.session_id, view.student_id, question.id, choice)


def test_start_session_new_learner_is_asked_a_check_question_first(container: Container) -> None:
    student = container.learners.create_student("Check-first")
    view = container.tutoring.start_session(student.id)
    assert view.pending_question is not None
    assert "lesson" not in _kinds(view)


def test_wrong_answers_lead_to_lessons_and_session_ends(container: Container) -> None:
    student = container.learners.create_student("Struggler")
    view = container.tutoring.start_session(student.id, turn_budget=10)
    while not view.is_finished and view.pending_question:
        view = _answer(container, view, correct=False)
    kinds = _kinds(view)
    assert "feedback" in kinds
    assert "lesson" in kinds
    assert view.is_finished
    assert container.tutoring.list_sessions(student.id)[0].is_finished


def test_correct_answers_raise_mastery_and_advance_concepts(container: Container) -> None:
    student = container.learners.create_student("Fast learner")
    view = container.tutoring.start_session(student.id, turn_budget=8)
    first_concept = view.pending_question.concept_id
    concepts_seen = {first_concept}
    while not view.is_finished and view.pending_question:
        concepts_seen.add(view.pending_question.concept_id)
        view = _answer(container, view, correct=True)
    mastery = container.learners.mastery_by_concept(student.id)
    assert mastery[first_concept] >= 0.8
    assert len(concepts_seen) > 1


def test_chat_message_mid_session_gets_a_reply_and_keeps_the_question(container: Container) -> None:
    student = container.learners.create_student("Curious")
    view = container.tutoring.start_session(student.id)
    question_id = view.pending_question.id
    view = container.tutoring.send_message(view.session_id, student.id, "What is cache-aside?")
    assert "chat" in _kinds(view)
    assert view.pending_question is not None and view.pending_question.id == question_id


def test_history_long_term_transcript_persists_in_database(container: Container) -> None:
    student = container.learners.create_student("Historian")
    view = container.tutoring.start_session(student.id, turn_budget=4)
    view = _answer(container, view, correct=False)
    history = container.tutoring.history(view.session_id, student.id)
    assert [entry.kind for entry in history] == _kinds(view)


def test_submit_answer_for_another_learners_session_is_rejected(container: Container) -> None:
    owner = container.learners.create_student("Owner")
    intruder = container.learners.create_student("Intruder")
    view = container.tutoring.start_session(owner.id)
    with pytest.raises(NotFoundError):
        container.tutoring.submit_answer(view.session_id, intruder.id, view.pending_question.id, 0)


def test_diagnoser_wrong_answer_on_dependent_concept_probes_and_finds_root_gap(container: Container) -> None:
    latency = container.curriculum.get_concept_by_key("latency_throughput")
    student = container.learners.create_student("Gap finder")
    view = container.tutoring.start_session(student.id, turn_budget=20)
    while view.pending_question.concept_id == latency.id:  # two lucky answers: "mastered", but not firmly
        view = _answer(container, view, correct=True)
    dependent = view.pending_question.concept_id

    view = _answer(container, view, correct=False)
    assert view.pending_question.concept_id == latency.id  # the Diagnoser probes the prerequisite
    assert view.transcript[-1].details.get("is_probe")

    view = _answer(container, view, correct=False)
    assert "diagnosis" in _kinds(view)
    assert latency.id in view.root_gap_concept_ids
    assert dependent != latency.id


def test_start_session_graph_step_timeout_becomes_a_retryable_error(
    container: Container, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.exceptions import StepTimeoutError

    def stuck(*_: object, **__: object) -> None:
        raise TimeoutError("step ran past step_timeout")

    monkeypatch.setattr(container.tutoring._graph, "invoke", stuck)
    student = container.learners.create_student("Patient")

    with pytest.raises(StepTimeoutError):
        container.tutoring.start_session(student.id)
