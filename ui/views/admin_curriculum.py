"""Review the curriculum: retire topics and links, approve or reject questions, have the Quizzer write more."""

from html import escape
from typing import Any

import streamlit as st

from ui.api_client import ApiError
from ui.components.session_state import client, show_error
from ui.components.theme import STATUS_TONES, chip, difficulty_chip, hero
from ui.constants import DEFAULT_QUESTIONS_PER_REQUEST, MAX_QUESTIONS_PER_REQUEST

_CURRICULUM_STATUSES = ["active", "retired"]
_QUESTION_FILTERS = {"Waiting for review": "pending", "Approved": "approved", "Rejected": "rejected", "All": None}
_SHOW_ALL = list(_QUESTION_FILTERS).index("All")


def render() -> None:
    hero(
        "Curriculum review",
        "Retire topics and prerequisite links that are wrong, and approve the questions the Quizzer writes "
        "before learners see them.",
    )
    api = client()
    try:
        curriculum = api.admin_curriculum()
        questions = api.admin_questions()
    except ApiError as error:
        show_error(error)
        return
    if notice := st.session_state.pop("curriculum_notice", None):
        st.success(notice)
    if st.button("Refresh", icon=":material/refresh:"):
        st.rerun()
    pending = sum(1 for record in questions if record["status"] == "pending")
    # Fixed labels: a label that changes (e.g. a live count) makes Streamlit reset to the first tab on every rerun.
    concepts_tab, edges_tab, questions_tab = st.tabs(["Topics", "Prerequisites", "Questions"], key="curriculum-tabs")
    names = {c["key"]: c["name"] for c in curriculum["concepts"]}
    with concepts_tab:
        st.caption(f"{len(curriculum['concepts'])} topics")
        for concept in curriculum["concepts"]:
            _status_record("concepts", concept["id"], concept["status"], concept_label(concept))
    with edges_tab:
        st.caption(f"{len(curriculum['edges'])} prerequisite links")
        for edge in curriculum["edges"]:
            _status_record("edges", edge["id"], edge["status"], edge_label(edge, names))
    with questions_tab:
        st.caption(f"{len(questions)} questions, {pending} waiting for review")
        concept_names = {c["id"]: c["name"] for c in curriculum["concepts"]}
        _generate_panel(curriculum["concepts"])
        shown = st.radio("Show", list(_QUESTION_FILTERS), horizontal=True, index=0 if pending else _SHOW_ALL)
        wanted = _QUESTION_FILTERS[shown]
        for record in questions:
            if wanted is None or record["status"] == wanted:
                _question_record(record, concept_names.get(record["question"]["concept_id"], ""))


def concept_label(concept: dict[str, Any]) -> str:
    """The topic row title; names are escaped because the row is rendered as HTML."""
    return f"**{escape(concept['name'])}** · level {concept['level']}"


def edge_label(edge: dict[str, Any], names: dict[str, str]) -> str:
    """The prerequisite row title, with both topic names escaped."""
    prerequisite = escape(names.get(edge["prerequisite_key"], edge["prerequisite_key"]))
    dependent = escape(names.get(edge["concept_key"], edge["concept_key"]))
    return f"**{prerequisite}** → needed for **{dependent}**"


def _status_record(kind: str, record_id: int, status: str, title: str) -> None:
    with st.container(border=True):
        left, right = st.columns([5, 2])
        with left:
            st.markdown(chip(status, STATUS_TONES.get(status, "gray")) + "  " + title, unsafe_allow_html=True)
        with right:
            target = "retired" if status == "active" else "active"
            if st.button("Retire" if target == "retired" else "Re-activate", key=f"{kind}-{record_id}"):
                _save(kind, record_id, target)


def _question_record(record: dict[str, Any], concept_name: str) -> None:
    question, status = record["question"], record["status"]
    with st.container(border=True):
        left, right = st.columns([5, 2])
        with left:
            st.markdown(
                chip(status, STATUS_TONES.get(status, "gray"))
                + difficulty_chip(question["difficulty"])
                + chip(record["origin"], "violet" if record["origin"] == "generated" else "gray")
                + chip(concept_name, "blue"),
                unsafe_allow_html=True,
            )
            st.markdown(f"**{question['stem']}**")
            for index, option in enumerate(question["options"]):
                if index == question["correct_index"]:
                    st.markdown(f":green[:material/check_circle:] {option['text']}")
                else:
                    misconception = f" — _{option['misconception']}_" if option.get("misconception") else ""
                    st.markdown(f":gray[:material/radio_button_unchecked:] {option['text']}{misconception}")
            st.caption(f"Explanation: {question['explanation']}")
            if question.get("citation"):
                st.caption(f"Source: {question['citation']}")
        with right:
            if status != "approved" and st.button("Approve", key=f"approve-{question['id']}", type="primary"):
                _save("questions", question["id"], "approved")
            if status != "rejected" and st.button("Reject", key=f"reject-{question['id']}"):
                _save("questions", question["id"], "rejected")


def _generate_panel(concepts: list[dict[str, Any]]) -> None:
    active = [c for c in concepts if c["status"] == "active"]
    with st.expander("Generate questions with the Quizzer", icon=":material/auto_awesome:"):
        st.caption(
            "The Quizzer writes questions from the library's passages, each citing its source. They wait here as "
            "pending and are only asked once you approve them."
        )
        topic = st.selectbox("Topic", active, format_func=lambda c: c["name"])
        count = st.slider("How many", 1, MAX_QUESTIONS_PER_REQUEST, DEFAULT_QUESTIONS_PER_REQUEST)
        if topic and st.button("Generate", type="primary"):
            try:
                queued = client().generate_questions(topic["id"], count)
            except ApiError as error:
                show_error(error)
                return
            st.session_state["curriculum_notice"] = (
                f"Writing {count} question(s) on {topic['name']} in the background. Press Refresh in a minute: "
                "they appear under Waiting for review. If none appear, the books may not cover this topic well "
                "enough to cite."
                if queued
                else f"Questions on {topic['name']} are already being written."
            )
            st.rerun()


def _save(kind: str, record_id: int, status: str) -> None:
    try:
        client().set_status(kind, record_id, status)
    except ApiError as error:
        show_error(error)
        return
    st.rerun()
