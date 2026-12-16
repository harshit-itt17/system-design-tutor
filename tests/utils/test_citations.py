from app.models.schemas.tutor_schema import Passage
from app.utils.citations import citation_list, is_grounded


def _passage(chunk_id: int) -> Passage:
    return Passage(chunk_id=chunk_id, source="ddia", section="Caching", text="text", url=None, score=1.0)


PARAGRAPH = "A cache keeps hot data close to the application so repeated reads avoid the slower database."


def test_is_grounded_every_paragraph_cited_returns_true() -> None:
    assert is_grounded(f"{PARAGRAPH} [1]\n\n{PARAGRAPH} [2]", [_passage(1), _passage(2)])


def test_is_grounded_uncited_paragraph_returns_false() -> None:
    assert not is_grounded(f"{PARAGRAPH} [1]\n\n{PARAGRAPH}", [_passage(1)])


def test_is_grounded_citation_to_missing_passage_returns_false() -> None:
    assert not is_grounded(f"{PARAGRAPH} [3]", [_passage(1)])


def test_citation_list_numbers_from_one() -> None:
    assert [c["number"] for c in citation_list([_passage(7), _passage(9)])] == [1, 2]


def test_cited_numbers_reads_numeric_markers_only() -> None:
    from app.utils.citations import cited_numbers

    assert cited_numbers("See [1] and [12], not [note] or [ 3 ].") == {"1", "12"}
    assert cited_numbers("No citations here.") == set()
