"""Mastery per concept and the prerequisite graph, coloured by mastery."""

import graphviz
import streamlit as st

from ui.api_client import ApiError
from ui.components.charts import concept_graph_dot, mastery_bars, render_dot_svg
from ui.components.session_state import client, require_learner, show_error
from ui.components.theme import hero, kpi
from ui.constants import MASTERY_THRESHOLD


def render() -> None:
    learner = require_learner()
    if learner is None:
        return
    hero("Your progress", "Mastery is the tutor's estimate that you know a concept, updated after every answer.")
    try:
        mastery = client().mastery(learner["id"])
        graph = client().concept_graph()
        sessions = client().list_sessions(learner["id"])
    except ApiError as error:
        show_error(error)
        return

    mastered = [m for m in mastery if m["is_mastered"]]
    practised = [m for m in mastery if m["attempts"] > 0]
    columns = st.columns(4)
    with columns[0]:
        kpi("Concepts mastered", f"{len(mastered)} / {len(mastery)}")
    with columns[1]:
        kpi("Average mastery", f"{sum(m['probability'] for m in mastery) / max(len(mastery), 1):.0%}")
    with columns[2]:
        kpi("Concepts practised", str(len(practised)))
    with columns[3]:
        kpi("Sessions", str(len(sessions)))

    st.markdown("#### Concept map")
    st.caption("Arrows point from a prerequisite to the concept that builds on it. Darker = higher mastery.")
    by_id = {m["concept_id"]: m["probability"] for m in mastery}
    dot_source = concept_graph_dot(graph, by_id)
    try:
        st.image(render_dot_svg(dot_source))
    except graphviz.ExecutableNotFound:
        st.graphviz_chart(dot_source, use_container_width=True)  # Graphviz not installed: draw in the browser

    st.markdown("#### Mastery by concept")
    st.plotly_chart(
        mastery_bars(mastery, MASTERY_THRESHOLD), use_container_width=True, config={"displayModeBar": False}
    )
    with st.expander("Table view"):
        st.dataframe(
            [
                {
                    "Concept": m["concept_name"],
                    "Level": m["level"],
                    "Mastery": f"{m['probability']:.0%}",
                    "Attempts": m["attempts"],
                    "Mastered": "yes" if m["is_mastered"] else "no",
                }
                for m in mastery
            ],
            hide_index=True,
            use_container_width=True,
        )
