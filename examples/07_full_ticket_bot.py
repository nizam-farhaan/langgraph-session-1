"""
07 - EVERYTHING TOGETHER: the full ticket bot.

Uses all concepts: state (+reducer), nodes, edges, conditional edges,
a loop, a checkpointer and human-in-the-loop.

LLM is OPTIONAL:
  - No key set      -> uses fake_classify (works offline).
  - GOOGLE_API_KEY  -> uses Gemini for classification.
    pip install langchain-google-genai
    export GOOGLE_API_KEY=...   (never hardcode keys in code)
  Swapping the "brain" changes ONE node. The graph stays the same.
  That is the point: LangGraph = the flow, the LLM = the brain inside a node.

Run:  python examples/07_full_ticket_bot.py
"""
import operator
import os
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from helpers import SAMPLE_TICKETS, fake_classify, show_graph

MAX_DRAFTS = 2


class TicketState(TypedDict):
    ticket: str
    category: str
    reply: str
    drafts: int
    approved: bool
    log: Annotated[list[str], operator.add]


def llm_classify(text: str) -> str:
    """Use Gemini if a key exists, otherwise the fake classifier."""
    if not os.getenv("GOOGLE_API_KEY"):
        return fake_classify(text)
    from langchain_google_genai import ChatGoogleGenerativeAI
    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    llm = ChatGoogleGenerativeAI(model=model_name)
    answer = llm.invoke(
        "Classify this support ticket as exactly one word: refund, bug or general.\n"
        f"Ticket: {text}"
    ).content.strip().lower()
    return answer if answer in {"refund", "bug", "general"} else "general"


# ---------------- nodes ----------------
def classify(state: TicketState) -> dict:
    cat = llm_classify(state["ticket"])
    return {"category": cat, "log": [f"classified as {cat}"]}


def draft(state: TicketState) -> dict:
    n = state.get("drafts", 0) + 1
    reply = f"Hi! About your {state['category']} issue: we're on it." + " Thanks!" * n
    return {"reply": reply, "drafts": n, "log": [f"draft #{n}"]}


def approval(state: TicketState) -> dict:
    decision = interrupt({"question": "Approve refund?", "reply": state["reply"]})
    ok = decision == "yes"
    return {"approved": ok, "log": [f"manager said {decision}"]}


def send(state: TicketState) -> dict:
    final = state["reply"] if state.get("approved", True) else "Refund declined."
    return {"reply": final, "log": ["sent"]}


# ---------------- routers ----------------
def after_draft(state: TicketState) -> Literal["draft", "approval", "send"]:
    if state["drafts"] < MAX_DRAFTS:
        return "draft"                         # loop: improve the draft
    return "approval" if state["category"] == "refund" else "send"


# ---------------- wiring ----------------
builder = StateGraph(TicketState)
for name, fn in [("classify", classify), ("draft", draft),
                 ("approval", approval), ("send", send)]:
    builder.add_node(name, fn)

builder.add_edge(START, "classify")
builder.add_edge("classify", "draft")
builder.add_conditional_edges("draft", after_draft)
builder.add_edge("approval", "send")
builder.add_edge("send", END)

graph = builder.compile(checkpointer=InMemorySaver())


def run(ticket_key: str, manager_answer: str = "yes") -> dict:
    config = {"configurable": {"thread_id": f"t-{ticket_key}"}}
    out = graph.invoke({"ticket": SAMPLE_TICKETS[ticket_key], "drafts": 0}, config)
    if "__interrupt__" in out:
        print(f"  [paused] manager asked: {out['__interrupt__'][0].value['question']}")
        out = graph.invoke(Command(resume=manager_answer), config)
    return out


if __name__ == "__main__":
    show_graph(graph)
    for key in SAMPLE_TICKETS:
        print(f"\n== {key} ticket ==")
        out = run(key)
        print("  log  :", out["log"])
        print("  reply:", out["reply"])
