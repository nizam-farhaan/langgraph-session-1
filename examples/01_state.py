"""
01 - STATE: the shared "patient file" every step reads and updates.

Analogy: In a hospital, a patient's FILE travels from department to department.
Each department reads it and writes its own notes. Nobody passes notes by hand.
In LangGraph, that file is the STATE.

Key ideas:
  - State is a TypedDict (a dict with fixed, typed keys).
  - A node returns ONLY the keys it wants to change (a partial update).
  - By default a new value OVERWRITES the old one.
  - With a REDUCER (Annotated[list, operator.add]) new values are APPENDED.

Run:  python examples/01_state.py
"""
import operator
from typing import Annotated, TypedDict

from langgraph.graph import StateGraph, START, END


class TicketState(TypedDict):
    ticket: str                               # overwrite (default)
    category: str                             # overwrite (default)
    log: Annotated[list[str], operator.add]   # APPEND (reducer)


def step_a(state: TicketState) -> dict:
    # Return only what changed. LangGraph merges it into the state.
    return {"category": "first-guess", "log": ["step_a ran"]}


def step_b(state: TicketState) -> dict:
    return {"category": "final-answer", "log": ["step_b ran"]}


builder = StateGraph(TicketState)
builder.add_node("step_a", step_a)
builder.add_node("step_b", step_b)
builder.add_edge(START, "step_a")
builder.add_edge("step_a", "step_b")
builder.add_edge("step_b", END)
graph = builder.compile()

if __name__ == "__main__":
    result = graph.invoke({"ticket": "hello", "category": "", "log": []})
    print("category:", result["category"])  # final-answer  (overwritten)
    print("log     :", result["log"])       # both entries  (appended)
    # Try it: remove Annotated[..., operator.add] from `log` and run again.
    # You will only see ['step_b ran'] - the reducer was doing the appending.
