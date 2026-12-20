"""Keeps only the parts of a book that teach: drops the table of contents, copyright and index pages, and the
reference lists at the end of chapters, so that search never returns a page of dots or a list of citations."""

import re

from app.constants.content import DOT_LEADER_RUN, NON_TEACHING_SECTION_TITLES, REFERENCE_ENTRIES_IN_A_LIST
from app.ingestion.chunker import Passage, Section

_REFERENCE_LIST_START = re.compile(r"\bReferences\s*\[1\]\s")
"""Where a chapter's reference list begins: the "References" heading followed by its first entry."""
_REFERENCE_ENTRY = re.compile(r"\[\d{1,3}\]\s+[A-Z][\w'’\-]+")
"""One entry of a reference list: "[12] Kleppmann". Prose citations ("as shown in [12].") do not match."""
_DOT_LEADER = re.compile(rf"(?:\.\s){{{DOT_LEADER_RUN},}}")
_TITLE_WORDS = re.compile(r"[a-z]+")


def teaching_sections(sections: list[Section]) -> list[Section]:
    """Sections that teach, each without the reference list at its end."""
    return [
        Section(section.title, without_reference_list(section.text))
        for section in sections
        if not is_non_teaching_section(section.title)
    ]


def is_non_teaching_section(title: str) -> bool:
    return " ".join(_TITLE_WORDS.findall(title.lower())) in NON_TEACHING_SECTION_TITLES


def without_reference_list(text: str) -> str:
    start = _REFERENCE_LIST_START.search(text)
    return text[: start.start()] if start else text


def is_teaching_passage(passage: Passage) -> bool:
    """False for what slipped past the section rules: part of a reference list, or a table of contents."""
    is_reference_list = len(_REFERENCE_ENTRY.findall(passage.text)) >= REFERENCE_ENTRIES_IN_A_LIST
    return not is_reference_list and not _DOT_LEADER.search(passage.text)
