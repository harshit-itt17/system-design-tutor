"""The tools the chat agent may call, created per answer so they know the learner and share citation numbers."""

from langchain_core.tools import BaseTool, tool

from app.agents import prompts
from app.constants.chat import SEARCH_TOOL_PASSAGES
from app.models.schemas.tutor_schema import Passage
from app.services.content_service import ContentService
from app.services.learner_service import LearnerService


def build_chat_tools(
    student_id: int,
    content: ContentService,
    learners: LearnerService,
    cited: list[Passage],
) -> list[BaseTool]:
    """`cited` collects every passage the agent retrieved, in citation-number order, for the stored answer."""

    @tool
    def search_books(query: str) -> str:
        """Search the uploaded system design books. Returns numbered passages to cite as [n]."""
        passages = content.search_book(query, limit=SEARCH_TOOL_PASSAGES)
        first_number = len(cited) + 1
        cited.extend(passages)
        return prompts.format_passages(passages, first_number) if passages else "No passages found."

    @tool
    def learner_progress() -> str:
        """This learner's mastery of the curriculum topics, to pitch the answer at their level."""
        practised = [m for m in learners.get_mastery(student_id) if m.attempts]
        if not practised:
            return "No quiz answers yet."
        return "\n".join(
            f"- {m.concept_name}: {m.probability:.0%}{' (mastered)' if m.is_mastered else ''}" for m in practised
        )

    return [search_books, learner_progress]
