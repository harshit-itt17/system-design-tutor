from app.models.schemas.tutor_schema import Passage
from app.utils.citations import citation_list, is_grounded, normalize_citations


def _passage(chunk_id: int) -> Passage:
    return Passage(chunk_id=chunk_id, source="ddia", section="Caching", text="text", url=None, score=1.0)


PARAGRAPH = "A cache keeps hot data close to the application so repeated reads avoid the slower database."


def test_is_grounded_every_paragraph_cited_returns_true() -> None:
    assert is_grounded(f"{PARAGRAPH} [1]\n\n{PARAGRAPH} [2]", [_passage(1), _passage(2)])


def test_is_grounded_full_width_citation_counts_as_a_citation() -> None:
    assert is_grounded(f"{PARAGRAPH} \u30101\u3011", [_passage(1)])  # 【1】, as gpt-oss writes it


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


def test_normalize_citations_full_width_brackets_become_square() -> None:
    assert normalize_citations("queueing delays\u30101\u3011 and [2]") == "queueing delays[1] and [2]"


def test_is_grounded_uncited_self_check_question_is_ignored() -> None:
    question = "**Check yourself:**  \nIf an API handles 5000 calls per second at 200 ms each, what limits a user?"
    assert is_grounded(f"{PARAGRAPH} [1]\n\n{question}", [_passage(1)])
