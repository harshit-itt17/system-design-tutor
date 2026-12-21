"""Citation helpers shared by the tutor's Content and Chat agents."""

from typing import Any

from app.constants.tutoring import GROUNDED_PARAGRAPH_MIN_CHARS, SELF_CHECK_LABEL
from app.models.schemas.tutor_schema import Passage

_CITATION_BRACKETS = str.maketrans({"\u3010": "[", "\u3011": "]"})
"""Some models (gpt-oss) write citations as 【1】; the app, its grounding check and its UI use [1]."""


def normalize_citations(text: str) -> str:
    """Model text with every citation marker in the [n] form, e.g. "delays【1】" -> "delays[1]"."""
    return text.translate(_CITATION_BRACKETS)


def citation_list(passages: list[Passage]) -> list[dict[str, Any]]:
    return [
        {"number": number, "chunk_id": p.chunk_id, "citation": p.citation, "url": p.url}
        for number, p in enumerate(passages, start=1)
    ]


def is_grounded(text: str, passages: list[Passage]) -> bool:
    """True when every substantial paragraph cites a passage that was actually provided.
    The closing self-check question tests the learner rather than stating facts, so it is not counted."""
    valid = {str(number) for number in range(1, len(passages) + 1)}
    paragraphs = [
        p for p in text.split("\n\n") if len(p.strip()) > GROUNDED_PARAGRAPH_MIN_CHARS and not _is_self_check(p)
    ]
    return bool(paragraphs) and all(cited_numbers(p) & valid for p in paragraphs)


def cited_numbers(text: str) -> set[str]:
    """Citation markers in the text, e.g. "see [1] and 【3】" -> {"1", "3"}; "[note]" is not a citation."""
    markers = (part.split("]", 1)[0] for part in normalize_citations(text).split("[")[1:] if "]" in part)
    return {marker for marker in markers if marker.isdigit()}


def _is_self_check(paragraph: str) -> bool:
    """The lesson's closing question, with or without Markdown emphasis, e.g. "**Check yourself:** ..."."""
    return paragraph.strip().lstrip("*_# ").startswith(SELF_CHECK_LABEL)
