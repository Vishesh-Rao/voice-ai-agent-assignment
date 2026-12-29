"""LangGraph wiring for the voice AI agent.

Nodes
-----
calling_agent  : greeting, IVR keypad, free text at the menu, missed calls
detail_agent   : understands free text (problem, landmark, preferred time)
rag_agent      : answers questions from the FAQ and price list
decision_agent : slot availability, offers, waiting list, visit status, schedule
human_handoff  : records handoffs and closes the call
"""
from __future__ import annotations

from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from agents.calling_agent import calling_agent_node
from agents.decision_agent import decision_node
from agents.detail_agent import detail_agent_node
from agents.human_handoff import human_handoff_node
from agents.rag_agent import rag_node
from agents.state import AgentState

NODES = {
    "calling_agent": calling_agent_node,
    "detail_agent": detail_agent_node,
    "rag_agent": rag_node,
    "decision_agent": decision_node,
    "human_handoff": human_handoff_node,
}


def entry_router(state: dict[str, Any]) -> str:
    """Pick the node that handles this graph invoke."""
    if state.get("no_answer"):
        return "calling_agent"
    stage = state.get("stage")
    if stage == "details":
        return "detail_agent"
    if stage == "offer_response":
        return "decision_agent"
    return "calling_agent"


def next_router(state: dict[str, Any]) -> str:
    """Follow the next_step that the last node wrote."""
    step = state.get("next_step") or "end"
    return step if step in NODE_TARGETS else "end"


NODE_TARGETS = {
    "calling_agent": "calling_agent",
    "detail_agent": "detail_agent",
    "rag_agent": "rag_agent",
    "decision_agent": "decision_agent",
    "human_handoff": "human_handoff",
    "end": END,
}


def build_graph(checkpointer: Any = None):
    """Build and compile the graph. One thread_id per phone call keeps its state."""
    builder = StateGraph(AgentState)
    for name, fn in NODES.items():
        builder.add_node(name, fn)
    builder.set_conditional_entry_point(
        entry_router,
        {"calling_agent": "calling_agent", "detail_agent": "detail_agent", "decision_agent": "decision_agent"},
    )
    for name in NODES:
        builder.add_conditional_edges(name, next_router, NODE_TARGETS)
    return builder.compile(checkpointer=checkpointer if checkpointer is not None else MemorySaver())
