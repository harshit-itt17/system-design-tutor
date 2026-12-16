"""Citation helpers shared by the tutor's Content and Chat agents."""

from typing import Any

from app.constants.tutoring import GROUNDED_PARAGRAPH_MIN_CHARS
from app.models.schemas.tutor_schema import Passage


def citation_list(passages: list[Passage]) -> list[dict[str, Any]]:
    return [
        {"number": number, "chunk_id": p.chunk_id, "citation": p.citation, "url": p.url}
        for number, p in enumerate(passages, start=1)
    ]


def is_grounded(text: str, passages: list[Passage]) -> bool:
    """True when every substantial paragraph cites a passage that was actually provided."""
    valid = {str(number) for number in range(1, len(passages) + 1)}
    paragraphs = [p for p in text.split("\n\n") if len(p.strip()) > GROUNDED_PARAGRAPH_MIN_CHARS]
    return bool(paragraphs) and all(cited_numbers(p) & valid for p in paragraphs)


def cited_numbers(text: str) -> set[str]:
    """Citation markers in the text, e.g. "see [1] and [3]" -> {"1", "3"}; "[note]" is not a citation."""
    markers = (part.split("]", 1)[0] for part in text.split("[")[1:] if "]" in part)
    return {marker for marker in markers if marker.isdigit()}
