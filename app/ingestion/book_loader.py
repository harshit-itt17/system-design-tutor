"""Reads a book you own (PDF, Markdown or text) into passages, e.g. your copy of DDIA."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.constants.content import MIN_PDF_PAGE_CHARS, TITLE_SEARCH_PDF_PAGES, TITLE_SEARCH_TEXT_CHARS
from app.core.exceptions import ValidationError
from app.ingestion.chunker import Passage, Section, chunk_sections, split_markdown_sections
from app.ingestion.teaching_text import is_teaching_passage, teaching_sections
from app.utils.logger import get_logger

logger = get_logger(__name__)

SUPPORTED_SUFFIXES = {".pdf", ".md", ".txt"}


@dataclass(frozen=True)
class BookText:
    """What validation and storage need from a file: its passages and where its own title can be found."""

    passages: list[Passage]
    embedded_title: str | None
    """The PDF's metadata title, when it has one."""
    opening_text: str
    """The first pages (PDF) or opening characters (Markdown, text), where a title page would be."""


def read_book(path: Path) -> BookText:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValidationError(f"Unsupported file type {suffix}; use one of {sorted(SUPPORTED_SUFFIXES)}")
    if suffix == ".pdf":
        return _read_pdf(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    sections = split_markdown_sections(text) if suffix == ".md" else [Section(path.stem, text)]
    return BookText(_teaching_passages(sections), embedded_title=None, opening_text=text[:TITLE_SEARCH_TEXT_CHARS])


def _read_pdf(path: Path) -> BookText:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    page_texts = [page.extract_text() or "" for page in reader.pages]
    chapter_starts = _pdf_chapter_starts(reader)
    pages_by_chapter: dict[str, list[str]] = {}
    for page_number, text in enumerate(page_texts):
        if len(text.strip()) >= MIN_PDF_PAGE_CHARS:
            chapter = _chapter_for_page(chapter_starts, page_number)
            pages_by_chapter.setdefault(chapter, []).append(text)
    # One section per chapter, so a chapter's chunks are not split at page breaks.
    sections = [Section(chapter, "\n\n".join(pages)) for chapter, pages in pages_by_chapter.items()]
    metadata_title = reader.metadata.title if reader.metadata else None
    return BookText(
        _teaching_passages(sections),
        embedded_title=str(metadata_title) if metadata_title else None,
        opening_text="\n".join(page_texts[:TITLE_SEARCH_PDF_PAGES]),
    )


def _teaching_passages(sections: list[Section]) -> list[Passage]:
    """Passages of the sections that teach; the opening pages are still kept apart for the title check."""
    return [passage for passage in chunk_sections(teaching_sections(sections)) if is_teaching_passage(passage)]


def _pdf_chapter_starts(reader: Any) -> list[tuple[int, str]]:
    starts = []
    for entry in reader.outline:
        if isinstance(entry, list):
            continue  # only top-level outline entries are chapters
        try:
            starts.append((reader.get_destination_page_number(entry), str(entry.title)))
        except Exception as error:  # noqa: BLE001 - malformed outline entries are common in PDFs
            logger.debug("Skipping outline entry: %s", error)
    return sorted(starts)


def _chapter_for_page(chapter_starts: list[tuple[int, str]], page_number: int) -> str:
    title = "Front matter"
    for start, chapter in chapter_starts:
        if start > page_number:
            break
        title = chapter
    return title
