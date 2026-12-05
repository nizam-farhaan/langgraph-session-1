"""
02 - NODES and EDGES: a simple straight-line workflow.

Analogy:
  NODE = a department in the hospital (does ONE job).
  EDGE = the hallway sign "after this, go there".

A node is just a Python function:   state in  ->  partial update out.
An edge is a fixed connection:      always go from A to B.
START and END are special built-in nodes.

    START -> classify -> draft_reply -> END

Run:  python examples/02_nodes_and_edges.py
"""
from typing import TypedDict

from langgraph.graph import StateGraph, START, END
from helpers import SAMPLE_TICKETS, fake_classify, show_graph


class TicketState(TypedDict):
    ticket: str
    category: str
    reply: str


# ---- Nodes: plain functions ----
def classify(state: TicketState) -> dict:
    return {"category": fake_classify(state["ticket"])}


def draft_reply(state: TicketState) -> dict:
    return {"reply": f"Thanks! Your {state['category']} ticket is being handled."}


# ---- Build the graph: 1) nodes  2) edges  3) compile ----
builder = StateGraph(TicketState)
builder.add_node("classify", classify)
builder.add_node("draft_reply", draft_reply)

builder.add_edge(START, "classify")
builder.add_edge("classify", "draft_reply")
builder.add_edge("draft_reply", END)

graph = builder.compile()   # compile = check the wiring, make it runnable

if __name__ == "__main__":
    show_graph(graph)
    out = graph.invoke({"ticket": SAMPLE_TICKETS["bug"]})
    print("\nFinal state:", out)
