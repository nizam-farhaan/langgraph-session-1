"""
06 - HUMAN-IN-THE-LOOP: pause, wait for a person, then continue.

Analogy: a refund needs a MANAGER'S SIGNATURE. The clerk prepares
everything, puts the file on the manager's desk, and goes home.
Tomorrow the manager signs, and the clerk continues from that exact point.

How:
  - Inside a node, call interrupt(payload). The graph STOPS there.
  - The state is saved by the CHECKPOINTER (so HITL needs one - must know!).
  - Later, resume with graph.invoke(Command(resume=answer), same thread_id).
  - interrupt() then RETURNS the human's answer and the node continues.

Gotcha: when resumed, the node runs again FROM ITS START.
So keep side effects (sending emails, charging cards) AFTER interrupt().

    START -> classify -> manager_approval (PAUSE) -> send_reply -> END

Run:  python examples/06_human_in_the_loop.py
"""
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from helpers import SAMPLE_TICKETS, fake_classify, show_graph


class TicketState(TypedDict):
    ticket: str
    category: str
    approved: bool
    reply: str


def classify(state: TicketState) -> dict:
    return {"category": fake_classify(state["ticket"])}


def manager_approval(state: TicketState) -> dict:
    if state["category"] != "refund":
        return {"approved": True}             # no approval needed

    # PAUSE HERE. The payload is what the manager sees.
    decision = interrupt({
        "question": "Approve this refund?",
        "ticket": state["ticket"],
    })
    # Code below runs only after a human resumes the graph.
    return {"approved": decision == "yes"}


def send_reply(state: TicketState) -> dict:
    if state["approved"]:
        return {"reply": f"Done: your {state['category']} request is resolved."}
    return {"reply": "Sorry, your refund request was declined."}


builder = StateGraph(TicketState)
builder.add_node("classify", classify)
builder.add_node("manager_approval", manager_approval)
builder.add_node("send_reply", send_reply)
builder.add_edge(START, "classify")
builder.add_edge("classify", "manager_approval")
builder.add_edge("manager_approval", "send_reply")
builder.add_edge("send_reply", END)

graph = builder.compile(checkpointer=InMemorySaver())   # required for interrupt

if __name__ == "__main__":
    show_graph(graph)
    config = {"configurable": {"thread_id": "ticket-123"}}

    # Run 1: the graph pauses at the manager.
    out = graph.invoke({"ticket": SAMPLE_TICKETS["refund"]}, config)
    print("\nPaused! Manager sees:", out["__interrupt__"][0].value)
    print("Waiting at node:", graph.get_state(config).next)

    # ... hours later, a manager answers (in class, type yes/no) ...
    answer = input("\nManager, approve? (yes/no): ").strip() or "yes"

    # Run 2: resume on the SAME thread with the human's answer.
    out = graph.invoke(Command(resume=answer), config)
    print("Final reply:", out["reply"])
