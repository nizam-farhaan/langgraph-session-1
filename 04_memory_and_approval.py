r"""
04 - MEMORY AND HUMAN APPROVAL: pause, stop the program, resume later.

Solves PROBLEM 1 (manual saving) and PROBLEM 3 (can't pause) from 01.

  CHECKPOINTER - saves the whole state after every step, automatically.
                 Here we use SQLite, so the save survives the program exiting.
  THREAD       - thread_id labels one saved run. Same id = continue it.
  interrupt()  - stops the graph inside a node and saves it.
  Command(resume=value) - continues a paused graph. interrupt() returns value.

    START -> classify -> draft --refund--> approval (PAUSE) --> send -> END
                               \--other------------------------>/

Run it in two steps, like a real app would:
  python 04_memory_and_approval.py          # runs, then PAUSES and EXITS
  python 04_memory_and_approval.py yes      # a new process resumes it (or: no)
  python 04_memory_and_approval.py reset    # start over
"""
import sqlite3
import sys
from typing import Literal, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt

from llm import ask_gemini

TICKET = "I was charged twice for order #123. Please refund me."
THREAD_ID = "ticket-123"
CONFIG = {"configurable": {"thread_id": THREAD_ID}}   # which saved run to use


class TicketState(TypedDict):
    ticket: str
    category: str
    reply: str
    approved: bool


def classify(state: TicketState) -> dict:
    answer = ask_gemini(
        "Classify this support ticket. Answer with one word: refund, bug or general.\n"
        f"Ticket: {state['ticket']}"
    ).lower().strip(" .")
    return {"category": answer if answer in {"refund", "bug", "general"} else "general"}


def draft(state: TicketState) -> dict:
    reply = ask_gemini(
        f"You are a customer support agent. Reply to this {state['category']} ticket.\n"
        "Assume the refund has been approved. Rules: at most 3 sentences, polite, "
        "sign off as 'Support Team', no placeholders like [Name].\n"
        f"Ticket: {state['ticket']}"
    )
    return {"reply": reply}


def approval(state: TicketState) -> dict:
    # The graph STOPS here. The dict is what the manager is shown.
    decision = interrupt({"question": "Approve this refund?", "draft_reply": state["reply"]})
    # This line runs only after someone resumes with Command(resume=...).
    # Note: on resume, this node runs again from its first line. So keep
    # LLM calls and side effects (emails, payments) out of the code BEFORE interrupt().
    return {"approved": decision == "yes"}


def send(state: TicketState) -> dict:
    # In real life: send the email. Here we print it.
    if state.get("approved") is False:
        print("\nSENT: Sorry, we could not approve your refund. Support Team")
    else:
        print("\nSENT:", state["reply"])
    return {}


def needs_approval(state: TicketState) -> Literal["approval", "send"]:
    return "approval" if state["category"] == "refund" else "send"


builder = StateGraph(TicketState)
builder.add_node("classify", classify)
builder.add_node("draft", draft)
builder.add_node("approval", approval)
builder.add_node("send", send)
builder.add_edge(START, "classify")
builder.add_edge("classify", "draft")
builder.add_conditional_edges("draft", needs_approval)
builder.add_edge("approval", "send")
builder.add_edge("send", END)


def show_pause(graph) -> None:
    question = graph.get_state(CONFIG).interrupts[0].value
    print("\nPAUSED at node 'approval'. The manager is shown:")
    print("  question   :", question["question"])
    print("  draft_reply:", question["draft_reply"])
    print("\nEverything is saved in tickets.db. The program now exits.")
    print("Resume later with:  python 04_memory_and_approval.py yes   (or: no)")


if __name__ == "__main__":
    # The checkpointer: every step is saved to tickets.db.
    # (InMemorySaver() also works, but forgets everything when Python exits.)
    checkpointer = SqliteSaver(sqlite3.connect("tickets.db", check_same_thread=False))
    graph = builder.compile(checkpointer=checkpointer)

    arg = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    saved = graph.get_state(CONFIG)           # what is saved for this thread?

    if arg == "reset":
        checkpointer.delete_thread(THREAD_ID)
        print("Saved run deleted. Start again with:  python 04_memory_and_approval.py")

    elif arg == "":
        # ---- Run 1: start (or continue) the run ----
        if saved.interrupts:
            print("This run is already paused, waiting for the manager.")
            show_pause(graph)
        elif saved.next:
            # A previous run stopped halfway (e.g. crash). Continue from the last checkpoint.
            print(f"A previous run stopped before {saved.next}. Continuing from the last save...")
            graph.invoke(None, CONFIG)
        else:
            print("Starting a new run for:", TICKET)
            graph.invoke({"ticket": TICKET}, CONFIG)
        if graph.get_state(CONFIG).interrupts and not saved.interrupts:
            show_pause(graph)

    elif arg in ("yes", "no"):
        # ---- Run 2: a NEW process, possibly hours later ----
        if not saved.interrupts:
            print("Nothing is waiting for approval. Run without arguments first.")
            sys.exit()
        print("Loaded the saved run from tickets.db. Category:", saved.values["category"])
        print(f"Manager answered: {arg}. Resuming...")
        graph.invoke(Command(resume=arg), CONFIG)

        # Every step was saved. This list is also what "time travel" uses.
        print("\nSaved checkpoints for this thread (newest first):")
        for snap in graph.get_state_history(CONFIG):
            print(f"  step {snap.metadata['step']:>2}   next node: {snap.next or '(finished)'}")

        checkpointer.delete_thread(THREAD_ID)   # clean up so the demo can run again

    else:
        print("Usage: python 04_memory_and_approval.py [yes | no | reset]")
