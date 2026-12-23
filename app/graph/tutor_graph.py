"""The fixed tutoring loop as a LangGraph StateGraph.

START -> planner -> content -> quizzer -> await_learner (interrupt)
                 \\-----------> quizzer        |-- answer  -> grade -> planner | diagnoser
                 \\-> wrap_up -> END            |-- message -> chat -> await_learner
                                               \\-- end     -> wrap_up
diagnoser -> quizzer (probe a prerequisite) | planner (root gap found)
"""

from dataclasses import dataclass

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import RetryPolicy
from sqlalchemy.exc import OperationalError

from app.agents import orchestrator as nodes
from app.agents.content_agent import ContentAgent
from app.agents.diagnoser_agent import DiagnoserAgent
from app.agents.orchestrator import Orchestrator
from app.agents.planner_agent import PlannerAgent
from app.agents.quizzer_agent import QuizzerAgent
from app.constants.tutoring import GRAPH_DB_RETRY_ATTEMPTS, GRAPH_STEP_TIMEOUT_SECONDS
from app.models.state.tutor_state import TutorState

# Transient database errors (a dropped connection) are retried; logic errors are not.
_DB_RETRY = RetryPolicy(max_attempts=GRAPH_DB_RETRY_ATTEMPTS, retry_on=OperationalError)


@dataclass(frozen=True)
class TutorAgents:
    orchestrator: Orchestrator
    planner: PlannerAgent
    content: ContentAgent
    quizzer: QuizzerAgent
    diagnoser: DiagnoserAgent


def build_tutor_graph(agents: TutorAgents, checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(TutorState)
    graph.add_node(nodes.PLANNER, agents.planner, retry_policy=_DB_RETRY)
    graph.add_node(nodes.CONTENT, agents.content, retry_policy=_DB_RETRY)
    graph.add_node(nodes.QUIZZER, agents.quizzer, retry_policy=_DB_RETRY)
    graph.add_node(nodes.AWAIT_LEARNER, agents.orchestrator.await_learner)
    graph.add_node(
        nodes.GRADE,
        lambda state: agents.quizzer.grade(state, int(state["learner_input"]["selected_index"])),
        retry_policy=_DB_RETRY,
    )
    graph.add_node(
        nodes.CHAT,
        lambda state: agents.content.answer_learner(state, str(state["learner_input"]["text"])),
        retry_policy=_DB_RETRY,
    )
    graph.add_node(nodes.DIAGNOSER, agents.diagnoser, retry_policy=_DB_RETRY)
    graph.add_node(nodes.WRAP_UP, agents.orchestrator.wrap_up)

    route = agents.orchestrator
    graph.add_edge(START, nodes.PLANNER)
    graph.add_conditional_edges(nodes.PLANNER, route.route_after_planner, [nodes.CONTENT, nodes.QUIZZER, nodes.WRAP_UP])
    graph.add_edge(nodes.CONTENT, nodes.QUIZZER)
    graph.add_conditional_edges(nodes.QUIZZER, route.route_after_quizzer, [nodes.AWAIT_LEARNER, nodes.PLANNER])
    graph.add_conditional_edges(
        nodes.AWAIT_LEARNER, route.route_learner_input, [nodes.GRADE, nodes.CHAT, nodes.WRAP_UP]
    )
    graph.add_edge(nodes.CHAT, nodes.AWAIT_LEARNER)
    graph.add_conditional_edges(nodes.GRADE, route.route_after_grade, [nodes.DIAGNOSER, nodes.PLANNER])
    graph.add_conditional_edges(nodes.DIAGNOSER, route.route_after_diagnoser, [nodes.QUIZZER, nodes.PLANNER])
    graph.add_edge(nodes.WRAP_UP, END)
    compiled = graph.compile(checkpointer=checkpointer)
    compiled.step_timeout = GRAPH_STEP_TIMEOUT_SECONDS  # one stuck step cannot hang a learner's request
    return compiled
