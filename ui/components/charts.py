"""Charts: mastery bars and the prerequisite graph."""

import textwrap
from html import escape
from typing import Any

import graphviz
import plotly.graph_objects as go

from ui.components.theme import BLUE, INK, MUTED

# Concept names are wrapped so the drawn map fits the page at full size.
_LABEL_WRAP_CHARS = 18
# Sequential blue ramp (light -> dark) for mastery on the concept graph.
_MASTERY_RAMP = ["#e8f1fc", "#bcd6f6", "#86b4ec", "#4f90e3", "#257de0", "#1a5aa6"]


def mastery_bars(mastery: list[dict[str, Any]], threshold: float) -> go.Figure:
    rows = sorted(mastery, key=lambda m: (m["level"], m["concept_name"]), reverse=True)
    figure = go.Figure(
        go.Bar(
            x=[m["probability"] for m in rows],
            y=[m["concept_name"] for m in rows],
            orientation="h",
            marker={"color": BLUE, "cornerradius": 4},
            text=[f"{m['probability']:.0%}" for m in rows],
            textposition="outside",
            textfont={"color": INK},
            hovertemplate="%{y}<br>Mastery %{x:.0%}<br>%{customdata} answers<extra></extra>",
            customdata=[m["attempts"] for m in rows],
        )
    )
    figure.add_vline(x=threshold, line={"color": MUTED, "dash": "dot", "width": 1})
    figure.add_annotation(
        x=threshold, y=1.04, yref="paper", text="mastered", showarrow=False, font={"color": MUTED, "size": 11}
    )
    _style(figure, height=40 * len(rows) + 60)
    figure.update_xaxes(range=[0, 1.12], tickformat=".0%", showgrid=True, gridcolor="#eef0f4")
    return figure


def concept_graph_dot(graph: dict[str, Any], mastery: dict[int, float] | None) -> str:
    """Graphviz DOT: arrows point from a prerequisite to the concept that needs it."""
    lines = [
        "digraph G {",
        'rankdir=TB; bgcolor="transparent"; nodesep=0.25; ranksep=0.55; pad=0.15;',
        'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=12, penwidth=1, color="#c9d3e3",'
        ' margin="0.2,0.1"];',
        'edge [color="#9aa6b8", arrowsize=0.7];',
    ]
    ids = {c["key"]: c["id"] for c in graph["concepts"]}
    for concept in graph["concepts"]:
        value = (mastery or {}).get(concept["id"])
        fill = (
            _MASTERY_RAMP[min(int((value or 0) * len(_MASTERY_RAMP)), len(_MASTERY_RAMP) - 1)]
            if value is not None
            else "#ffffff"
        )
        font = "#ffffff" if value is not None and value >= 0.6 else INK
        name = "\\n".join(textwrap.wrap(escape(concept["name"]), _LABEL_WRAP_CHARS))
        label = name + (f"\\n{value:.0%}" if value is not None else "")
        lines.append(f'"{concept["key"]}" [label="{label}", fillcolor="{fill}", fontcolor="{font}"];')
    for edge in graph["edges"]:
        if edge["concept_key"] in ids and edge["prerequisite_key"] in ids:
            lines.append(f'"{edge["prerequisite_key"]}" -> "{edge["concept_key"]}";')
    lines.append("}")
    return "\n".join(lines)


def render_dot_svg(dot_source: str) -> str:
    """Lay out and draw the graph on the server; raises graphviz.ExecutableNotFound without Graphviz."""
    return graphviz.Source(dot_source).pipe(format="svg").decode("utf-8")


def _style(figure: go.Figure, height: int) -> None:
    figure.update_layout(
        height=height,
        margin={"l": 10, "r": 30, "t": 30, "b": 10},
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font={"color": INK, "size": 12},
        hoverlabel={"bgcolor": "#ffffff", "font": {"color": INK}},
    )
