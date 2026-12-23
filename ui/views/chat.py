"""Open-ended chat with the tutor: ask anything, keep following up, come back to any conversation later."""

import itertools
from collections.abc import Iterator
from typing import Any

import streamlit as st

from ui.api_client import ApiError, ChatEvent
from ui.components.session_state import client, require_learner, show_error
from ui.components.transcript import render_citations
from ui.constants import CHAT_PANEL_HEIGHT_PX

_ACTIVE_CONVERSATIONS = "active_conversations"
"""Session-state key: learner id -> the conversation open on this page."""
_HISTORY_HIDDEN = "chat_history_hidden"
"""Session-state key: True while the conversation side panel is collapsed."""


def render() -> None:
    learner = require_learner()
    if learner is None:
        return
    try:
        conversations = client().list_conversations(learner["id"])
    except ApiError as error:
        show_error(error)
        return
    active_conversations: dict[int, int] = st.session_state.setdefault(_ACTIVE_CONVERSATIONS, {})
    conversation = _open_conversation(learner, active_conversations)

    if st.session_state.get(_HISTORY_HIDDEN, False):
        main_column = st.container()
    else:
        side_column, main_column = st.columns([1, 4], gap="small")
        with side_column, st.container(key="chat-side"):
            _history_panel(learner, conversations, active_conversations)
    with main_column, st.container(key="chat-main"):
        _conversation(learner, active_conversations, conversation)


def _open_conversation(learner: dict[str, Any], active_conversations: dict[int, int]) -> dict[str, Any] | None:
    conversation_id = active_conversations.get(learner["id"])
    if conversation_id is None:
        return None
    try:
        return client().get_conversation(learner["id"], conversation_id)
    except ApiError as error:
        show_error(error)
        active_conversations.pop(learner["id"], None)
        return None


def _history_panel(
    learner: dict[str, Any], conversations: list[dict[str, Any]], active_conversations: dict[int, int]
) -> None:
    """The side panel: a new-chat button, then every conversation, newest first."""
    if st.button("New chat", icon=":material/add:", type="primary", use_container_width=True):
        active_conversations.pop(learner["id"], None)
        st.rerun()
    st.caption("Your conversations" if conversations else "Your conversations will appear here.")
    active_id = active_conversations.get(learner["id"])
    for item in conversations:
        is_active = item["id"] == active_id
        if st.button(
            item["title"],
            key=f"conversation-{item['id']}",
            type="secondary" if is_active else "tertiary",
            icon=":material/chat:" if is_active else ":material/chat_bubble_outline:",
            help=item["title"],
            use_container_width=True,
        ):
            active_conversations[learner["id"]] = item["id"]
            st.rerun()


def _conversation(
    learner: dict[str, Any], active_conversations: dict[int, int], conversation: dict[str, Any] | None
) -> None:
    """A fixed title, the messages scrolling below it, and the input fixed at the bottom, all centred.
    A new and an open conversation use the same frame, so nothing moves when the page opens."""
    with st.container(key="chat-header"):
        is_hidden = st.session_state.get(_HISTORY_HIDDEN, False)
        controls, title = st.columns([1, 11] if is_hidden else [1, 23], vertical_alignment="center")
        with controls, st.container(horizontal=True, gap="small"):
            if st.button(
                "",
                key="chat-toggle-history",
                icon=":material/left_panel_open:" if is_hidden else ":material/left_panel_close:",
                type="tertiary",
                help="Show conversations" if is_hidden else "Hide conversations",
            ):
                st.session_state[_HISTORY_HIDDEN] = not is_hidden
                st.rerun()
            if is_hidden and st.button(
                "", key="chat-new-compact", icon=":material/add:", type="tertiary", help="New chat"
            ):
                active_conversations.pop(learner["id"], None)
                st.rerun()
        with title:
            st.markdown(f"#### {conversation['title'] if conversation else 'New conversation'}")
        st.caption("Answers are grounded in the books in the Library, with sources you can open.")

    messages = st.container(height=CHAT_PANEL_HEIGHT_PX, border=False, key="chat-messages")
    with messages:
        if conversation and conversation["messages"]:
            for message in conversation["messages"]:
                _message(message)
        else:
            with st.container(key="chat-empty"):
                st.markdown("Ask anything about system design to start, then keep following up.")

    prompt = st.chat_input("Message the tutor...")
    if prompt:
        with messages:
            _send(learner, active_conversations, prompt)


def _message(message: dict[str, Any]) -> None:
    if message["role"] == "learner":
        with st.chat_message("user", avatar=":material/person:"):
            st.markdown(message["content"])
        return
    with st.chat_message("assistant", avatar=":material/smart_toy:"):
        st.markdown(message["content"])
        render_citations(message["citations"])
        if message.get("is_grounded") is False:
            st.caption(":material/warning: Parts of this answer do not cite a source; check them against the books.")


def _send(learner: dict[str, Any], active_conversations: dict[int, int], prompt: str) -> None:
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(prompt)
    with st.chat_message("assistant", avatar=":material/smart_toy:"):
        try:
            if learner["id"] not in active_conversations:
                active_conversations[learner["id"]] = client().start_conversation(learner["id"])["id"]
            events = client().stream_chat_message(learner["id"], active_conversations[learner["id"]], prompt)
            with st.spinner("Searching the books..."):
                first = next(events, None)  # retrieval happens before the first word arrives
            st.write_stream(_tokens(first, events))
        except ApiError as error:
            show_error(error)
            return
    st.rerun()  # redraw from the stored conversation, with citations and the grounding check


def _tokens(first: ChatEvent | None, events: Iterator[ChatEvent]) -> Iterator[str]:
    """The text pieces of a streamed reply, for st.write_stream (the final "done" event is not text)."""
    for name, payload in itertools.chain([first] if first else [], events):  # lazily: keep it streaming
        if name == "token":
            yield str(payload.get("text") or "")
