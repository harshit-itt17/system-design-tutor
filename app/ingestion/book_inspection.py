"""The checks an uploaded book must pass, as pure functions over its text (no database, no network)."""

import hashlib
import re
from collections.abc import Iterable, Mapping

from app.constants.content import BOOK_TITLE_MAX_CHARS
from app.ingestion.book_loader import BookText

_WORDS = re.compile(r"[a-z0-9]+")


def normalise_text(text: str) -> str:
    """Case, spaces and punctuation ignored: "Designing Data-Intensive Apps" -> "designing data intensive apps"."""
    return " ".join(_WORDS.findall(text.lower()))


def title_matches(typed_title: str, book: BookText) -> bool:
    """The typed title is the file's own title, or a whole line on its first pages (case and punctuation ignored).
    A whole-line match, not a substring: "Data" must not match "Designing Data-Intensive Applications"."""
    wanted = normalise_text(typed_title)
    candidates = [book.embedded_title or "", *book.opening_text.splitlines()]
    return bool(wanted) and any(wanted == normalise_text(candidate) for candidate in candidates)


def title_found_in_file(book: BookText) -> str:
    """What to show the admin when the typed title does not match."""
    if book.embedded_title:
        return book.embedded_title.strip()[:BOOK_TITLE_MAX_CHARS]
    first_line = next((line.strip(" #\t") for line in book.opening_text.splitlines() if line.strip(" #\t")), "")
    return first_line[:BOOK_TITLE_MAX_CHARS] or "no title found"


def passage_hash(text: str) -> str:
    """Identical passages hash alike even if spacing or case differs, so a re-upload is recognised."""
    return hashlib.sha256(normalise_text(text).encode()).hexdigest()


def covered_topics(passage_texts: Iterable[str], keywords_by_topic: Mapping[str, list[str]]) -> list[str]:
    """Topics with at least one keyword in some passage (whole words; a trailing plural "s" also counts)."""
    corpus = "\n".join(passage_texts).lower()
    return [
        topic
        for topic, keywords in keywords_by_topic.items()
        if any(re.search(rf"\b{re.escape(keyword.lower())}s?\b", corpus) for keyword in keywords)
    ]
