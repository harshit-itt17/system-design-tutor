"""The not-covered rule: with no matching passage, nothing is written by the LLM and the learner is told so."""

from typing import Any

from app.agents.content_agent import ContentAgent
from app.models.schemas.tutor_schema import ConceptView, Passage
from tests.fakes import ScriptedLlm

CACHING = ConceptView(id=3, key="caching", name="Caching", description="Keeping copies of data", level=1)


class _EmptyLibrary:
    def search_book(self, query: str, limit: int = 4) -> list[Passage]:
        return []

    def search_topic(self, concept: ConceptView, limit: int = 4) -> list[Passage]:
        return []


class _Curriculum:
    def get_concept(self, concept_id: int) -> ConceptView:
        return CACHING


def _agent(llm: ScriptedLlm) -> ContentAgent:
    return ContentAgent(llm, _EmptyLibrary(), _Curriculum(), learners=None)  # type: ignore[arg-type]


def _never_called(messages: list[Any]) -> str:
    raise AssertionError("the LLM must not be asked to write without a source")


def test_uncovered_topic_skips_llm() -> None:
    llm = ScriptedLlm(_never_called)
    update = _agent(llm).run({"student_id": 1, "focus_stack": [CACHING.id], "turn": 4})  # type: ignore[typeddict-item]

    message = update["transcript"][0]
    assert message["kind"] == "plan"
    assert "isn't covered" in message["content"] and "Caching" in message["content"]
    assert update["lesson_counts"] == {str(CACHING.id): 1}  # counted, so the Planner does not plan it again
    assert llm.calls == []


def test_uncovered_question_skips_llm() -> None:
    llm = ScriptedLlm(_never_called)
    state = {"student_id": 1, "focus_stack": [CACHING.id], "transcript": []}
    update = _agent(llm).answer_learner(state, "How do Bloom filters work?")  # type: ignore[arg-type]

    learner, tutor = update["transcript"]
    assert learner["content"] == "How do Bloom filters work?"
    assert "isn't covered" in tutor["content"]
    assert llm.calls == []
