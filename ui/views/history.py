"""Long-term conversation history: every past session and its full transcript."""

import streamlit as st

from ui.api_client import ApiError
from ui.components.session_state import client, require_learner, show_error
from ui.components.theme import chip, hero
from ui.components.transcript import render_transcript


def render() -> None:
    learner = require_learner()
    if learner is None:
        return
    hero(
        "Session history",
        "Every session is kept, with the path the Planner chose.",
    )
    try:
        sessions = client().list_sessions(learner["id"])
    except ApiError as error:
        show_error(error)
        return
    if not sessions:
        st.info("No sessions yet. Start one on the Learn page.")
        return
    for session in sessions:
        status = chip("Finished", "green") if session["is_finished"] else chip("In progress", "blue")
        started = session["started_at"][:16].replace("T", " ")
        with st.expander(f"{started} UTC · {session['turn_count']} turns"):
            st.markdown(status, unsafe_allow_html=True)
            if not session["is_finished"] and st.button("Resume on Learn page", key=f"resume-{session['session_id']}"):
                st.session_state.setdefault("active_sessions", {})[learner["id"]] = session["session_id"]
                st.success("Resumed. Open the Learn page to continue.")
            if st.button("Show transcript", key=f"history-{session['session_id']}"):
                try:
                    render_transcript(client().history(learner["id"], session["session_id"]))
                except ApiError as error:
                    show_error(error)
