"""The book library behind every lesson: validated books, uploads and removals."""

from html import escape
from typing import Any

import streamlit as st

from ui.api_client import ApiError
from ui.components.session_state import client, show_error
from ui.components.theme import STATUS_TONES, chip, hero, kpi

_WORKING = {"queued", "processing"}


def render() -> None:
    hero(
        "Library",
        "Lessons and chat answers come only from these books. Each upload is checked by title and content, "
        "compared with the books already here, then split into passages and embedded in the background.",
    )
    try:
        library = client().library()
    except ApiError as error:
        show_error(error)
        return
    if notice := st.session_state.pop("library_notice", None):
        st.success(notice)

    books: list[dict[str, Any]] = library["books"]
    ready = [book for book in books if book["status"] == "ready"]
    columns = st.columns(3)
    with columns[0]:
        kpi("Books", f"{library['max_books'] - library['free_slots']} / {library['max_books']}", "ready or in progress")
    with columns[1]:
        kpi("Free slots", str(library["free_slots"]))
    with columns[2]:
        kpi("Passages", str(sum(book["passage_count"] for book in ready)), f"from {len(ready)} ready book(s)")

    st.markdown("#### Books")
    if any(book["status"] in _WORKING for book in books):
        st.info("A book is being checked and embedded. Press Refresh to follow it.", icon=":material/hourglass_top:")
    if st.button("Refresh"):
        st.rerun()
    if not books:
        st.caption("No books yet. Upload one below.")
    for book in books:
        _book_row(book)

    if library["free_slots"] > 0:
        _upload_form(library)
    else:
        st.warning(f"The library already has {library['max_books']} books; remove one to upload another.")


def book_label(book: dict[str, Any]) -> str:
    """The bold title and status chip; the title is escaped because it comes from the uploaded file."""
    return f"**{escape(book['title'])}**  " + chip(book["status"], STATUS_TONES.get(book["status"], "gray"))


def _book_row(book: dict[str, Any]) -> None:
    with st.container(border=True):
        left, right = st.columns([5, 2])
        with left:
            st.markdown(book_label(book), unsafe_allow_html=True)
            details = f"{book['file_name']} · uploaded {book['uploaded_at'][:16].replace('T', ' ')} UTC"
            if book["status"] == "ready":
                details += f" · {book['passage_count']} passages"
            st.caption(details)
            if book["rejection_reason"]:
                st.error(book["rejection_reason"], icon=":material/block:")
        with right:
            if book["status"] == "processing":
                st.caption("Being processed; it can be removed once it is ready or rejected.")
                return
            if book["status"] == "rejected":  # nothing was stored: no confirmation needed
                if st.button("Dismiss", key=f"remove-{book['id']}", use_container_width=True):
                    _remove(book)
            elif st.button("Remove", key=f"remove-{book['id']}", icon=":material/delete:", use_container_width=True):
                _confirm_removal(book)


@st.dialog("Remove this book?")
def _confirm_removal(book: dict[str, Any]) -> None:
    st.markdown(
        f"**{book['title']}** and its {book['passage_count']} passages will be deleted. Lessons and chat will stop "
        "using it; past conversations keep their citations."
    )
    remove, cancel = st.columns(2)
    if remove.button("Remove", type="primary", use_container_width=True):
        _remove(book)
    if cancel.button("Cancel", use_container_width=True):
        st.rerun()


def _remove(book: dict[str, Any]) -> None:
    try:
        client().remove_book(book["id"])
    except ApiError as error:
        show_error(error)
        return
    st.session_state["library_notice"] = f"Removed {book['title']}."
    st.rerun()


def _upload_form(library: dict[str, Any]) -> None:
    st.markdown("#### Add a book")
    st.caption(
        f"PDF, Markdown or text, up to {library['max_upload_mb']} MB. Type the title exactly as it appears in the "
        "book: it is checked against the file's own title. The book must cover at least "
        f"{library['min_topics_covered']} curriculum topics."
    )
    with st.form("upload-book", clear_on_submit=True):
        upload = st.file_uploader("Book file", type=["pdf", "md", "txt"])
        title = st.text_input(
            "Title", max_chars=library["title_max_chars"], placeholder="Designing Data-Intensive Applications"
        )
        if not st.form_submit_button("Upload", type="primary"):
            return
    if upload is None or not title.strip():
        st.warning("Choose a file and type its title.")
        return
    with st.spinner(f"Uploading {upload.name}..."):
        try:
            book = client().upload_book(upload.name, upload.getvalue(), title.strip())
        except ApiError as error:
            show_error(error)
            return
    st.session_state["library_notice"] = (
        f"{book['title']} was accepted and is being checked in the background. Press Refresh to follow it."
    )
    st.rerun()
