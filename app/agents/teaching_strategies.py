"""Strategy pattern: how a lesson is shaped, chosen per learner. Add a style by adding a class."""

from abc import ABC, abstractmethod

from app.constants.tutoring import OFFLINE_EXCERPT_MAX_CHARS, OFFLINE_LESSON_EXCERPTS, TeachingStyle
from app.models.schemas.tutor_schema import ConceptView, Passage


class TeachingStrategy(ABC):
    @abstractmethod
    def instructions(self) -> str:
        """Style guidance for the lesson prompt."""

    @abstractmethod
    def offline_lesson(self, concept: ConceptView, passages: list[Passage]) -> str:
        """A lesson built from the sources alone, used when no LLM is available."""


class ExampleFirstStrategy(TeachingStrategy):
    def instructions(self) -> str:
        return (
            "Open with a concrete example or scenario taken from the source passages (cite it) that shows "
            "the problem, then name and define the concept, then generalise."
        )

    def offline_lesson(self, concept: ConceptView, passages: list[Passage]) -> str:
        return _extractive(concept, passages, intro=f"Let's look at how real systems handle **{concept.name}**.")


class TheoryFirstStrategy(TeachingStrategy):
    def instructions(self) -> str:
        return (
            "Open with a precise definition and the problem it solves, explain the mechanism and its "
            "trade-offs, then close with one short example."
        )

    def offline_lesson(self, concept: ConceptView, passages: list[Passage]) -> str:
        return _extractive(concept, passages, intro=f"**{concept.name}**: {concept.description}")


_STRATEGIES: dict[str, TeachingStrategy] = {
    TeachingStyle.EXAMPLE_FIRST: ExampleFirstStrategy(),
    TeachingStyle.THEORY_FIRST: TheoryFirstStrategy(),
}


def strategy_for(style: str) -> TeachingStrategy:
    return _STRATEGIES.get(style, _STRATEGIES[TeachingStyle.EXAMPLE_FIRST])


def _extractive(concept: ConceptView, passages: list[Passage], intro: str) -> str:
    if not passages:
        return f"{intro}\n\n{concept.description}"
    excerpts = [
        f"{first_sentences(passage.text)} [{number}]"
        for number, passage in enumerate(passages[:OFFLINE_LESSON_EXCERPTS], 1)
    ]
    return "\n\n".join([intro, *excerpts])


def first_sentences(text: str, max_chars: int = OFFLINE_EXCERPT_MAX_CHARS) -> str:
    lines = [line.strip().lstrip("*-• ").strip() for line in text.splitlines() if not line.startswith("#")]
    cleaned = " ".join(_sentence(line) for line in lines if line)
    if len(cleaned) <= max_chars:
        return cleaned
    cut = cleaned[:max_chars]
    return cut[: cut.rfind(". ") + 1] or cut


def _sentence(line: str) -> str:
    """List items become sentences, so flattened bullets still read naturally."""
    return line if line.endswith((".", ":", "?", "!")) else f"{line}."
