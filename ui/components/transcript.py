"""Renders a session transcript as a conversation, each entry styled by what it is."""

from html import escape
from typing import Any

import streamlit as st

from ui.components.theme import chip, difficulty_chip

_LABELS = "ABCD"
_AVATARS = {
    "lesson": ":material/menu_book:",
    "question": ":material/quiz:",
    "feedback": ":material/check_circle:",
    "diagnosis": ":material/troubleshoot:",
    "plan": ":material/route:",
    "chat": ":material/forum:",
}


def render_transcript(entries: list[dict[str, Any]], hide_last_question: bool = False) -> None:
    last_question = max((i for i, e in enumerate(entries) if e["kind"] == "question"), default=-1)
    for index, entry in enumerate(entries):
        if hide_last_question and index == last_question:
            continue  # shown as the interactive question card instead
        _render_entry(entry)


def _render_entry(entry: dict[str, Any]) -> None:
    kind, details = entry["kind"], entry.get("details", {})
    if entry["role"] == "learner":
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(entry["content"])
        return
    avatar = (
        ":material/lightbulb:"
        if kind == "feedback" and not details.get("is_correct")
        else _AVATARS.get(kind, ":material/smart_toy:")
    )
    with st.chat_message("assistant", avatar=avatar):
        if kind == "lesson":
            _lesson(entry["content"], details)
        elif kind == "question":
            _question(entry["content"], details)
        elif kind == "feedback":
            _feedback(entry["content"], details)
        elif kind == "diagnosis":
            st.markdown(
                f'<div class="card diagnosis"><b>Diagnosis</b><br>{_md_bold(entry["content"])}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(entry["content"])
            if details.get("citations"):
                render_citations(details["citations"])


def _lesson(content: str, details: dict[str, Any]) -> None:
    badges = [chip(str(details.get("concept_name", "Lesson")), "blue")]
    if details.get("is_reteach"):
        badges.append(chip("Re-explained", "orange"))
    badges.append(
        chip(
            "Grounded" if details.get("is_grounded") else "Check sources",
            "green" if details.get("is_grounded") else "gray",
        )
    )
    if not details.get("is_generated"):
        badges.append(chip("From the sources (offline mode)", "violet"))
    st.markdown(" ".join(badges), unsafe_allow_html=True)
    st.markdown(content)
    render_citations(details.get("citations", []))


def _question(content: str, details: dict[str, Any]) -> None:
    tag = chip(
        "Diagnostic check" if details.get("is_probe") else str(details.get("concept_name", "Question")),
        "violet" if details.get("is_probe") else "blue",
    )
    st.markdown(tag + difficulty_chip(details.get("difficulty")), unsafe_allow_html=True)
    st.markdown(f"**{content}**")
    for label, option in zip(_LABELS, details.get("options", []), strict=False):
        st.markdown(f"{label}. {option}")


def _feedback(content: str, details: dict[str, Any]) -> None:
    mastery = details.get("mastery_after")
    if mastery is not None:
        st.markdown(
            chip(f"Mastery now {mastery:.0%}", "green" if details.get("is_correct") else "orange"),
            unsafe_allow_html=True,
        )
    (st.success if details.get("is_correct") else st.warning)(
        content, icon=":material/check_circle:" if details.get("is_correct") else ":material/lightbulb:"
    )


def render_citations(citations: list[dict[str, Any]]) -> None:
    if not citations:
        return
    links = []
    for item in citations:
        label = f"[{item['number']}] {escape(item['citation'])}"
        url = item.get("url") or ""
        is_web_link = url.startswith(("http://", "https://"))
        links.append(f'<a href="{escape(url)}" target="_blank" rel="noopener">{label}</a>' if is_web_link else label)
    st.markdown(f'<div class="cite">Sources: {" · ".join(links)}</div>', unsafe_allow_html=True)


def _md_bold(text: str) -> str:
    """Escape, then turn **x** into <b>x</b> for the few tutor-authored messages shown in cards."""
    parts = escape(text).split("**")
    return "".join(f"<b>{p}</b>" if i % 2 else p for i, p in enumerate(parts))
