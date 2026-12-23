from app.ingestion.book_inspection import (
    covered_topics,
    normalise_text,
    passage_hash,
    title_found_in_file,
    title_matches,
)
from app.ingestion.book_loader import BookText

KEYWORDS = {
    "Caching": ["cache", "caching"],
    "Load balancing": ["load balancer"],
    "Storage engines": ["B-tree", "LSM-tree"],
    "Consistent hashing": ["consistent hashing"],
}


def _book(opening: str, embedded_title: str | None = None) -> BookText:
    return BookText(passages=[], embedded_title=embedded_title, opening_text=opening)


def test_normalise_ignores_formatting() -> None:
    assert normalise_text("  Designing Data-Intensive   Applications!") == "designing data intensive applications"


def test_title_matches_first_page() -> None:
    book = _book("O'Reilly\nDesigning Data-Intensive Applications\nMartin Kleppmann")
    assert title_matches("designing data intensive applications", book)


def test_title_matches_metadata() -> None:
    assert title_matches("System Design Interview", _book("Chapter 1", embedded_title="System Design Interview"))


def test_missing_title_rejected() -> None:
    assert not title_matches("Some Other Book", _book("# Designing Data-Intensive Applications"))


def test_partial_title_rejected() -> None:
    book = _book("# Designing Data-Intensive Applications", embedded_title="Designing Data-Intensive Applications")
    assert not title_matches("Data", book)
    assert not title_matches("Applications", book)
    assert not title_matches("Notes", _book("Notes on Caching"))


def test_symbol_title_rejected() -> None:
    assert not title_matches("---", _book("--- anything"))


def test_title_prefers_metadata() -> None:
    assert title_found_in_file(_book("Cover", embedded_title="Real Title")) == "Real Title"
    assert title_found_in_file(_book("\n\n# Notes on Caching\nmore")) == "Notes on Caching"
    assert title_found_in_file(_book("")) == "no title found"


def test_hash_ignores_spacing() -> None:
    assert passage_hash("A cache  keeps data.") == passage_hash("a cache keeps data")
    assert passage_hash("A cache keeps data.") != passage_hash("A queue keeps data.")


def test_topics_count_plurals() -> None:
    text = "Load balancers spread traffic. A cache helps. B-trees store pages."
    assert covered_topics([text], KEYWORDS) == ["Caching", "Load balancing", "Storage engines"]


def test_topics_ignore_substrings() -> None:
    assert covered_topics(["The cachet of the brand"], KEYWORDS) == []


def test_novel_covers_no_topics() -> None:
    novel = "It was a bright cold day in April, and the clocks were striking thirteen."
    assert covered_topics([novel], KEYWORDS) == []
