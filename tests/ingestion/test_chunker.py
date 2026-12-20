from app.ingestion.chunker import Section, chunk_sections, clean_inline, split_markdown_sections, teaching_paragraphs

MARKDOWN = """# Guide
## Caching
### Cache-aside
The application reads from the cache first and loads from the database on a miss, then fills the cache.

Source: [Scalability](https://example.com)

![diagram](images/x.png)
## Load balancing
Load balancers distribute incoming requests across a pool of servers to improve availability and throughput.
"""


def test_split_markdown_sections_keeps_heading_path() -> None:
    titles = [section.title for section in split_markdown_sections(MARKDOWN)]
    assert "Caching > Cache-aside" in titles
    assert "Guide > Load balancing" in titles


def test_split_markdown_sections_hash_inside_code_block_is_not_a_heading() -> None:
    markdown = "# Shell\n\n```\n# this is a comment, not a heading\nrun --fast\n```\n"
    assert [section.title for section in split_markdown_sections(markdown)] == ["Shell"]


def test_chunk_sections_drops_attribution_and_image_lines() -> None:
    passages = chunk_sections(split_markdown_sections(MARKDOWN))
    text = " ".join(passage.text for passage in passages)
    assert "reads from the cache first" in text
    assert "Source:" not in text
    assert "images/x.png" not in text


def test_teaching_paragraphs_text_after_html_block_is_kept() -> None:
    """An HTML block (a centred image) ends at a blank line; the text after it must not be swallowed."""
    markdown = (
        '<p align="center">\n<img src="cap.png">\n</p>\n\n'
        "In a distributed computer system, you can only support two of the following guarantees.\n"
    )
    assert teaching_paragraphs(markdown) == [
        "In a distributed computer system, you can only support two of the following guarantees."
    ]


def test_teaching_paragraphs_table_is_one_block_of_rows() -> None:
    markdown = "| Duration | Downtime |\n|---|---|\n| Per year | 8h 45min 57s |\n| Per month | 43m 49.7s |\n"
    assert teaching_paragraphs(markdown) == ["Duration | Downtime\nPer year | 8h 45min 57s\nPer month | 43m 49.7s"]


def test_teaching_paragraphs_inline_formatting_does_not_add_spaces() -> None:
    markdown = "Generally, you should aim for **maximal throughput** with *acceptable latency*."
    assert teaching_paragraphs(markdown) == [
        "Generally, you should aim for maximal throughput with acceptable latency."
    ]


def test_chunk_sections_long_section_is_split_with_overlap() -> None:
    sentences = [f"Sentence number {index} explains one more detail about caching." for index in range(40)]
    section_markdown = "# T\n\n" + "\n\n".join(sentences)

    passages = chunk_sections(split_markdown_sections(section_markdown), chunk_size=400, chunk_overlap=100)

    assert len(passages) > 1
    assert all(len(passage.text) <= 400 for passage in passages)
    assert [passage.ordinal for passage in passages] == list(range(len(passages)))
    first_tail = passages[0].text.split("\n\n")[-1]
    assert first_tail in passages[1].text  # the overlap repeats the end of the previous passage


def test_clean_inline_strips_links_and_html() -> None:
    assert clean_inline("See <b>this</b> [guide](http://x)") == "See this guide"


def test_chunk_sections_repeated_section_title_keeps_ordinals_unique() -> None:
    paragraph = "Disadvantages: the cache can serve stale data until the entry expires or is invalidated."
    sections = [Section("Cache > Disadvantage(s)", paragraph), Section("Cache > Disadvantage(s)", paragraph)]

    passages = chunk_sections(sections)

    assert [(p.section, p.ordinal) for p in passages] == [
        ("Cache > Disadvantage(s)", 0),
        ("Cache > Disadvantage(s)", 1),
    ]
