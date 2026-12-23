import pytest

from app.ingestion.chunker import Passage, Section
from app.ingestion.teaching_text import (
    is_non_teaching_section,
    is_teaching_passage,
    teaching_sections,
    without_reference_list,
)

PROSE_WITH_CITATIONS = "Leaders send writes to followers [12]. As shown in [13, 14], lag can grow."
REFERENCE_LIST = (
    '[1] Michael Stonebraker: "One Size Fits All," at ICDE, 2005. '
    '[2] Walter L. Heimerdinger: "A Conceptual Framework," 1992. '
    '[3] Ding Yuan: "Simple Testing Can Prevent Most Critical Failures," at OSDI, 2014.'
)


def _passage(text: str) -> Passage:
    return Passage(section="Chapter 5. Replication", ordinal=0, text=text)


@pytest.mark.parametrize("title", ["Table of Contents", "CONTENTS", "Copyright", "Index", "table-of-contents"])
def test_front_matter_skipped(title: str) -> None:
    assert is_non_teaching_section(title)


@pytest.mark.parametrize("title", ["Chapter 5. Replication", "About this Book", "Indexes and B-trees"])
def test_chapters_are_kept(title: str) -> None:
    assert not is_non_teaching_section(title)


def test_refs_cut_at_heading() -> None:
    chapter = f"Summary: replication keeps copies. References {REFERENCE_LIST}"
    assert without_reference_list(chapter) == "Summary: replication keeps copies. "


def test_text_without_refs_kept() -> None:
    assert without_reference_list(PROSE_WITH_CITATIONS) == PROSE_WITH_CITATIONS


def test_toc_and_refs_dropped() -> None:
    sections = [
        Section("Table of Contents", "1. Replication . . . . . . . 151"),
        Section("Chapter 5. Replication", f"Followers copy the leader. References {REFERENCE_LIST}"),
    ]
    assert teaching_sections(sections) == [Section("Chapter 5. Replication", "Followers copy the leader. ")]


def test_cited_prose_kept() -> None:
    assert is_teaching_passage(_passage(PROSE_WITH_CITATIONS))


def test_reference_entry_dropped() -> None:
    assert not is_teaching_passage(_passage(REFERENCE_LIST))


def test_toc_leaders_dropped() -> None:
    assert not is_teaching_passage(_passage("5. Replication . . . . . . . . . . . . 151"))
