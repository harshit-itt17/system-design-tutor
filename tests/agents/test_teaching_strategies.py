from app.agents.teaching_strategies import first_sentences


def test_bullets_become_sentences() -> None:
    text = "In write-behind, the application does the following:\n* Add entry in cache\n* Write to the data store"
    assert first_sentences(text) == (
        "In write-behind, the application does the following: Add entry in cache. Write to the data store."
    )


def test_long_text_cut_at_sentence() -> None:
    text = "First sentence here. " * 50
    result = first_sentences(text, max_chars=100)
    assert result.endswith(".") and len(result) <= 100
