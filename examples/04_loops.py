r"""
04 - LOOPS (cycles): try, check, try again.

This is THE feature that separates LangGraph from a simple chain.
Agents need loops: "draft -> review -> not good? -> draft again".

Analogy: a student writes an essay, the teacher reviews it,
and returns it for rewriting until it is good enough.

Safety: every loop needs an EXIT. We use two:
  1. our own max_attempts counter (business rule)
  2. LangGraph's recursion_limit (safety net against infinite loops)

    START -> draft -> review --(good or too many tries)--> END
               ^         |
               \--retry--/

Run:  python examples/04_loops.py
"""
from typing import Literal, TypedDict

from langgraph.errors import GraphRecursionError
from langgraph.graph import StateGraph, START, END
from helpers import show_graph

MAX_ATTEMPTS = 3


class DraftState(TypedDict):
    ticket: str
    reply: str
    attempts: int


def draft(state: DraftState) -> dict:
    n = state.get("attempts", 0) + 1
    # Fake "improvement": each draft gets a bit longer.
    reply = "Sorry for the trouble." + " We are fixing it." * n
    print(f"  draft #{n}: {reply!r}")
    return {"reply": reply, "attempts": n}


def review(state: DraftState) -> Literal["draft", "__end__"]:
    good_enough = len(state["reply"]) > 60          # fake quality check
    if good_enough or state["attempts"] >= MAX_ATTEMPTS:
        return END
    return "draft"                                  # loop back!


builder = StateGraph(DraftState)
builder.add_node("draft", draft)
builder.add_edge(START, "draft")
builder.add_conditional_edges("draft", review)
graph = builder.compile()


def broken_review(state: DraftState) -> str:
    return "draft"                                  # BUG: never exits


bad = StateGraph(DraftState)
bad.add_node("draft", draft)
bad.add_edge(START, "draft")
bad.add_conditional_edges("draft", broken_review, ["draft"])
bad_graph = bad.compile()


if __name__ == "__main__":
    show_graph(graph)
    print("\nGood loop:")
    out = graph.invoke({"ticket": "app crashes", "attempts": 0})
    print("Final after", out["attempts"], "attempts")

    print("\nBroken loop (no exit) - recursion_limit saves us:")
    try:
        bad_graph.invoke({"ticket": "x", "attempts": 0}, {"recursion_limit": 5})
    except GraphRecursionError:
        print("  -> GraphRecursionError: stopped after 5 steps")
