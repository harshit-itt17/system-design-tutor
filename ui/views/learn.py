"""The tutoring session: lessons, questions, feedback, diagnoses and free chat."""

from typing import Any

import streamlit as st

from ui.api_client import ApiError
from ui.components.session_state import client, require_learner, show_error
from ui.components.theme import chip, difficulty_chip, hero
from ui.components.transcript import render_transcript
from ui.constants import DEFAULT_TURN_BUDGET, MAX_TURN_BUDGET_CHOICE, MIN_TURN_BUDGET_CHOICE

_LABELS = "ABCD"


def render() -> None:
    learner = require_learner()
    if learner is None:
        return
    sessions: dict[int, str] = st.session_state.setdefault("active_sessions", {})
    session_id = sessions.get(learner["id"])
    if session_id is None:
        _start_panel(learner)
        return
    try:
        view = client().get_session(learner["id"], session_id)
    except ApiError as error:
        show_error(error)
        if error.status_code == 404:  # the session is gone; other errors may be temporary
            sessions.pop(learner["id"], None)
        return
    _session(learner, view)


def _start_panel(learner: dict[str, Any]) -> None:
    hero(
        f"Hi {learner['name']} — ready to learn?",
        "The tutor checks what you know, finds the real reason behind a wrong answer, teaches exactly that from "
        "the books in your Library, and remembers your progress.",
    )
    left, right = st.columns([2, 1])
    with left:
        st.markdown("#### How a session works")
        st.markdown(
            "1. **Planner** picks the next concept you're ready for.\n"
            "2. **Quizzer** checks you with a question.\n"
            "3. On a miss, **Diagnoser** probes the prerequisites to find the root gap.\n"
            "4. **Content agent** teaches that gap with cited sources, then you practise again.\n"
            "5. Ask the tutor anything at any time in the chat box."
        )
    with right, st.container(border=True):
        _resume_button(learner)
        st.markdown("#### New session")
        budget = st.slider(
            "Session length (turns)",
            MIN_TURN_BUDGET_CHOICE,
            MAX_TURN_BUDGET_CHOICE,
            DEFAULT_TURN_BUDGET,
            help="Each lesson or question is one turn.",
        )
        if st.button("Start learning", type="primary", use_container_width=True):
            with st.spinner("Planning your session..."):
                try:
                    view = client().start_session(learner["id"], budget)
                except ApiError as error:
                    show_error(error)
                    return
            st.session_state["active_sessions"][learner["id"]] = view["session_id"]
            st.rerun()


def _resume_button(learner: dict[str, Any]) -> None:
    """Sessions outlive the browser tab: offer to continue the latest unfinished one."""
    try:
        sessions = client().list_sessions(learner["id"])
    except ApiError:
        return
    unfinished = next((s for s in sessions if not s["is_finished"]), None)
    if unfinished is None:
        return
    st.markdown("#### Continue where you left off")
    st.caption(f"{unfinished['turn_count']} turns so far")
    if st.button("Resume session", use_container_width=True):
        st.session_state["active_sessions"][learner["id"]] = unfinished["session_id"]
        st.rerun()
    st.divider()


def _session(learner: dict[str, Any], view: dict[str, Any]) -> None:
    top = st.columns([3, 1])
    with top[0]:
        st.markdown(f"### Session with {learner['name']}")
        st.progress(
            min(view["turn"] / max(view["turn_budget"], 1), 1.0), text=f"Turn {view['turn']} of {view['turn_budget']}"
        )
    with top[1]:
        if not view["is_finished"] and st.button("End session", use_container_width=True):
            with st.spinner("Wrapping up and saving what we learned..."):
                _act(lambda: client().end_session(learner["id"], view["session_id"]))
        if view["is_finished"] and st.button("Start a new session", type="primary", use_container_width=True):
            st.session_state["active_sessions"].pop(learner["id"], None)
            st.rerun()

    question = view.get("pending_question")
    render_transcript(view["transcript"], hide_last_question=question is not None)
    if question:
        _question_card(learner, view, question)
    if not view["is_finished"]:
        prompt = st.chat_input("Ask the tutor anything about the current topic...")
        if prompt:
            with st.spinner("Thinking..."):
                _act(lambda: client().chat(learner["id"], view["session_id"], prompt))


def _question_card(learner: dict[str, Any], view: dict[str, Any], question: dict[str, Any]) -> None:
    probe = next((e for e in reversed(view["transcript"]) if e["kind"] == "question"), None)
    is_probe = bool(probe and probe["details"].get("is_probe"))
    with st.container(border=True):
        tag = chip("Diagnostic check: testing a prerequisite", "violet") if is_probe else chip("Your turn", "blue")
        st.markdown(tag + difficulty_chip(question.get("difficulty")), unsafe_allow_html=True)
        st.markdown(f"#### {question['stem']}")
        st.markdown('<div class="option-hint">Pick one answer.</div>', unsafe_allow_html=True)
        for index, option in enumerate(question["options"]):
            if st.button(f"{_LABELS[index]}.  {option}", key=f"opt-{question['id']}-{index}", use_container_width=True):
                with st.spinner("Checking your answer..."):
                    _act(lambda i=index: client().answer(learner["id"], view["session_id"], question["id"], i))


def _act(call: Any) -> None:
    try:
        call()
    except ApiError as error:
        show_error(error)
        return
    st.rerun()
