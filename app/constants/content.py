"""Source material: uploaded books, how their text is chunked, and upload limits."""

from enum import StrEnum

# --- Chunking: headings first, then a size-based split with overlap -------------------------------
MARKDOWN_HEADINGS_TO_SPLIT_ON = (("#", "h1"), ("##", "h2"), ("###", "h3"), ("####", "h4"))
SECTION_PATH_DEPTH = 2
"""Headings kept in a section's citation path, innermost last: "Cache > Cache-aside"."""
SECTION_TITLE_MAX_CHARS = 300
CHUNK_SIZE_CHARS = 1000
CHUNK_OVERLAP_CHARS = 150
"""Shared with the previous passage of the same section, so an idea cut at a boundary stays findable."""
MIN_PARAGRAPH_CHARS = 40
"""Shorter blocks are image captions, stray links and headers-as-text; they carry no teaching content."""
ATTRIBUTION_PREFIX = "Source:"
MIN_PDF_PAGE_CHARS = 100
"""PDF pages with less text (covers, blank and image-only pages) are skipped."""

# --- The library: uploaded books and their validation -----------------------------------------------
MAX_BOOK_UPLOAD_MB = 100
UPLOAD_READ_CHUNK_BYTES = 1024 * 1024
MAX_BOOKS = 15
"""Books that are queued, being processed or ready; rejected uploads do not take a slot."""
BOOK_TITLE_MIN_CHARS = 3
BOOK_TITLE_MAX_CHARS = 120
FILE_NAME_MAX_CHARS = 255
TITLE_SEARCH_PDF_PAGES = 2
"""The typed title must appear in the PDF's metadata title or in its first pages."""
TITLE_SEARCH_TEXT_CHARS = 4000
"""For Markdown and text files, the opening characters searched for the title (roughly two pages)."""
PASSAGE_OVERLAP_LIMIT = 0.8
"""A book whose passages match a loaded book's this much or more is the same book under another title."""
MIN_TOPICS_COVERED = 3
"""A book must mention the keywords of at least this many curriculum topics to count as a system design book."""


class BookStatus(StrEnum):
    """queued -> processing -> ready | rejected. Only ready books are searched."""

    QUEUED = "queued"
    PROCESSING = "processing"
    READY = "ready"
    REJECTED = "rejected"


# --- Text that is part of a book but teaches nothing: never stored as a passage --------------------------
NON_TEACHING_SECTION_TITLES = frozenset({"table of contents", "contents", "copyright", "index"})
"""Section titles (compared case- and punctuation-insensitively) whose text is dropped."""
REFERENCE_ENTRIES_IN_A_LIST = 3
"""A passage with this many "[12] Author ..." entries is part of a reference list, not teaching text."""
DOT_LEADER_RUN = 5
"""". . . . ." this long is a table-of-contents dot leader."""
