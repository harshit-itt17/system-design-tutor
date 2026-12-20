"""Splits documents into passages with LangChain's text splitters.

1. ExperimentalMarkdownSyntaxTextSplitter: one section per heading; its heading path ("Cache > Cache-aside") is
   the citation. Unlike MarkdownHeaderTextSplitter it keeps blank lines, which Markdown needs: an HTML block
   (e.g. a centred image) ends only at a blank line, so without them the text after it would be swallowed.
2. A CommonMark parser (markdown-it) renders each section, and its block elements become clean paragraphs:
   links keep their text, HTML and images disappear, attribution lines are dropped.
3. RecursiveCharacterTextSplitter: passages of about CHUNK_SIZE_CHARS, breaking at paragraph, line, sentence
   and word boundaries in that order, with CHUNK_OVERLAP_CHARS shared between neighbours of a section.
"""

from collections import Counter
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag
from langchain_text_splitters import ExperimentalMarkdownSyntaxTextSplitter, RecursiveCharacterTextSplitter
from markdown_it import MarkdownIt

from app.constants.content import (
    ATTRIBUTION_PREFIX,
    CHUNK_OVERLAP_CHARS,
    CHUNK_SIZE_CHARS,
    MARKDOWN_HEADINGS_TO_SPLIT_ON,
    MIN_PARAGRAPH_CHARS,
    SECTION_PATH_DEPTH,
    SECTION_TITLE_MAX_CHARS,
)

_HEADING_KEYS = [key for _, key in MARKDOWN_HEADINGS_TO_SPLIT_ON]
_TEXT_BLOCKS = ["p", "li", "pre", "table", "h5", "h6"]
"""Block elements that hold teaching text (h1-h4 are already the section path)."""
_markdown = MarkdownIt("commonmark").enable("table")


@dataclass(frozen=True)
class Section:
    title: str
    text: str


@dataclass(frozen=True)
class Passage:
    section: str
    ordinal: int
    text: str


def split_markdown_sections(markdown: str) -> list[Section]:
    """One section per heading; text before the first heading has no citation path and is dropped."""
    splitter = ExperimentalMarkdownSyntaxTextSplitter(headers_to_split_on=list(MARKDOWN_HEADINGS_TO_SPLIT_ON))
    sections = []
    for document in splitter.split_text(markdown):
        headings = [clean_inline(document.metadata[key]) for key in _HEADING_KEYS if key in document.metadata]
        if headings and document.page_content.strip():
            sections.append(Section(" > ".join(headings[-SECTION_PATH_DEPTH:]), document.page_content))
    return sections


def chunk_sections(
    sections: list[Section], chunk_size: int = CHUNK_SIZE_CHARS, chunk_overlap: int = CHUNK_OVERLAP_CHARS
) -> list[Passage]:
    """Ordinals count on across sections that share a title, so (section, ordinal) stays unique per book."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    passages: list[Passage] = []
    next_ordinal: Counter[str] = Counter()
    for section in sections:
        title = section.title[:SECTION_TITLE_MAX_CHARS]
        for chunk in splitter.split_text("\n\n".join(teaching_paragraphs(section.text))):
            passages.append(Passage(title, next_ordinal[title], chunk))
            next_ordinal[title] += 1
    return passages


def teaching_paragraphs(markdown: str) -> list[str]:
    """The section's paragraphs, list items, code blocks and table rows as plain text, minus noise."""
    document = BeautifulSoup(_markdown.render(markdown), "html.parser")
    paragraphs = []
    for block in document.find_all(_TEXT_BLOCKS):
        if not isinstance(block, Tag) or (block.name == "li" and block.find("p")):
            continue  # a list item's own paragraphs are visited separately
        text = _block_text(block)
        if len(text) >= MIN_PARAGRAPH_CHARS and not text.startswith(ATTRIBUTION_PREFIX):
            paragraphs.append(text)
    return paragraphs


def clean_inline(text: str) -> str:
    """Inline Markdown or HTML as plain text: "See <b>this</b> [guide](http://x)" -> "See this guide"."""
    return BeautifulSoup(_markdown.renderInline(text), "html.parser").get_text().strip()


def _block_text(block: Tag) -> str:
    """A table becomes one row per line; code keeps its layout; prose has its whitespace collapsed."""
    if block.name == "table":
        rows = [
            " | ".join(" ".join(cell.get_text().split()) for cell in row.find_all(["th", "td"]))
            for row in block.find_all("tr")
        ]
        return "\n".join(rows)
    if block.name == "pre":
        return block.get_text().strip()
    return " ".join(block.get_text().split())
