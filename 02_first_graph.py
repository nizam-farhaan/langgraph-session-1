"""
02 - YOUR FIRST GRAPH: state, nodes, edges.

The same bot as 01, but only the first two steps (classify, draft),
built as a LangGraph graph so you can see the building blocks.

  STATE  - one dict shared by every step. You define its keys.
  NODE   - a Python function: takes the state, returns only the keys it changed.
  EDGE   - a fixed connection: "after this node, run that node".
  START / END - where the graph begins and stops.

    START -> classify -> draft_reply -> END

Run:  python 02_first_graph.py
"""
import operator
from typing import Annotated, TypedDict

from langgraph.graph import StateGraph, START, END

from llm import ask_gemini


# ---------- 1. STATE ----------
# Every node reads from and writes to this dict.
class TicketState(TypedDict):
    ticket: str                               # replaced on each write (default)
    category: str                             # replaced on each write (default)
    reply: str                                # replaced on each write (default)
    log: Annotated[list[str], operator.add]   # REDUCER: new items are appended


# ---------- 2. NODES ----------
# A node returns ONLY what it changed. LangGraph merges it into the state.
def classify(state: TicketState) -> dict:
    answer = ask_gemini(
        "Classify this support ticket. Answer with one word: refund, bug or general.\n"
        f"Ticket: {state['ticket']}"
    ).lower().strip(" .")
    category = answer if answer in {"refund", "bug", "general"} else "general"
    return {"category": category, "log": [f"classified as {category}"]}


def draft_reply(state: TicketState) -> dict:
    reply = ask_gemini(
        f"You are a customer support agent. Reply to this {state['category']} ticket.\n"
        "Rules: at most 3 sentences, polite, say what happens next, "
        "sign off as 'Support Team', no placeholders like [Name].\n"
        f"Ticket: {state['ticket']}"
    )
    return {"reply": reply, "log": ["drafted a reply"]}


# ---------- 3. EDGES, then compile ----------
builder = StateGraph(TicketState)
builder.add_node("classify", classify)
builder.add_node("draft_reply", draft_reply)

builder.add_edge(START, "classify")
builder.add_edge("classify", "draft_reply")
builder.add_edge("draft_reply", END)

graph = builder.compile()  # checks the wiring and returns a runnable graph


if __name__ == "__main__":
    # The graph can draw itself.
    print("Graph diagram (paste into https://mermaid.live):")
    print(graph.get_graph().draw_mermaid())

    result = graph.invoke({"ticket": "The app crashes every time I click Login."})

    print("category:", result["category"])
    print("reply   :", result["reply"])
    print("log     :", result["log"])  # both entries kept, thanks to the reducer

    # Try it: change `log` to plain `list[str]` (no Annotated) and run again.
    # You will only see ['drafted a reply']. Without a reducer, each write replaces.
