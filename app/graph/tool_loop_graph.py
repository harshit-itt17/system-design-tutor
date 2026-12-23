"""A tool-calling loop as a LangGraph StateGraph: the model either calls tools or answers.

START -> agent --(tool calls)--> tools -> agent ... --(no tool calls)--> END

The explicit graph (rather than the deprecated prebuilt create_react_agent) keeps the loop visible, bounded by the
caller's recursion limit, and streamable node by node.
"""

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition

AGENT_NODE = "agent"
TOOLS_NODE = "tools"


def build_tool_loop(
    model: BaseChatModel, tools: list[BaseTool], fallback: BaseChatModel | None = None
) -> CompiledStateGraph:
    bound: Runnable = model.bind_tools(tools)
    if fallback is not None:
        bound = bound.with_fallbacks([fallback.bind_tools(tools)])

    def call_model(state: MessagesState) -> dict[str, list]:
        return {"messages": [bound.invoke(state["messages"])]}

    graph = StateGraph(MessagesState)
    graph.add_node(AGENT_NODE, call_model)
    graph.add_node(TOOLS_NODE, ToolNode(tools))
    graph.add_edge(START, AGENT_NODE)
    graph.add_conditional_edges(AGENT_NODE, tools_condition, [TOOLS_NODE, END])
    graph.add_edge(TOOLS_NODE, AGENT_NODE)
    return graph.compile()
