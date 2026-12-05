r"""
05 - PARALLEL NODES AND SUPERSTEPS: how LangGraph actually runs a graph.

  SUPERSTEP - LangGraph runs a graph in rounds. In each round it:
                1. finds every node that is ready,
                2. runs them (in PARALLEL if there is more than one),
                3. waits for all of them, then applies their updates together.
              One round = one superstep. A checkpoint is saved after each one,
              and the recursion limit counts supersteps.

  FAN-OUT  - one node has edges to several nodes: they run in the same superstep.
  FAN-IN   - a node that waits for several nodes to finish before it runs.
  REDUCER  - needed when parallel nodes write the same key in the same round.

               /-> check_sentiment -\
    START ->  <                      > draft_reply -> END
               \-> check_urgency   -/

    superstep 1: check_sentiment + check_urgency (at the same time)
    superstep 2: draft_reply (after BOTH finish)

Run:  python 05_parallel_and_supersteps.py
"""
import operator
import time
from typing import Annotated, TypedDict

from langgraph.graph import StateGraph, START, END

from llm import ask_gemini

TICKET = "This is the THIRD time the app crashed during checkout. I'm losing customers!"


class TicketState(TypedDict):
    ticket: str
    # Both parallel nodes write to `notes` in the same superstep.
    # The reducer tells LangGraph to combine both writes.
    # Try it: remove Annotated[...] and you get InvalidUpdateError.
    notes: Annotated[list[str], operator.add]
    reply: str


start_time = time.time()   # reset just before the run, in __main__


def stamp() -> str:
    return f"{time.time() - start_time:4.1f}s"


def check_sentiment(state: TicketState) -> dict:
    print(f"  [{stamp()}] check_sentiment started")
    mood = ask_gemini(
        f"In one word, what is the customer's mood (calm, annoyed, angry)?\nTicket: {state['ticket']}"
    ).lower().strip(" .")
    print(f"  [{stamp()}] check_sentiment finished: {mood}")
    return {"notes": [f"mood: {mood}"]}


def check_urgency(state: TicketState) -> dict:
    print(f"  [{stamp()}] check_urgency started")
    urgency = ask_gemini(
        f"In one word, how urgent is this ticket (low, medium, high)?\nTicket: {state['ticket']}"
    ).lower().strip(" .")
    print(f"  [{stamp()}] check_urgency finished: {urgency}")
    return {"notes": [f"urgency: {urgency}"]}


def draft_reply(state: TicketState) -> dict:
    # Runs only after BOTH checks are done, and sees both notes.
    print(f"  [{stamp()}] draft_reply started, sees notes: {state['notes']}")
    reply = ask_gemini(
        "You are a customer support agent. Reply to this ticket.\n"
        f"Match your tone and priority to these notes: {', '.join(state['notes'])}.\n"
        "Rules: at most 3 sentences, sign off as 'Support Team', no placeholders like [Name].\n"
        f"Ticket: {state['ticket']}"
    )
    return {"reply": reply}


builder = StateGraph(TicketState)
builder.add_node("check_sentiment", check_sentiment)
builder.add_node("check_urgency", check_urgency)
builder.add_node("draft_reply", draft_reply)

builder.add_edge(START, "check_sentiment")                         # fan-out
builder.add_edge(START, "check_urgency")                           # fan-out
builder.add_edge(["check_sentiment", "check_urgency"], "draft_reply")  # fan-in: wait for both
builder.add_edge("draft_reply", END)

graph = builder.compile()


if __name__ == "__main__":
    print("Graph diagram (paste into https://mermaid.live):")
    print(graph.get_graph().draw_mermaid())

    # stream() gives you events as the graph runs, instead of only at the end.
    #   "debug"  events include the superstep number of each node.
    #   "values" events carry the full state after each superstep.
    print("Running (watch the timestamps: both checks start together):")
    start_time = time.time()
    final_state = {}
    for mode, event in graph.stream(
        {"ticket": TICKET, "notes": []}, stream_mode=["debug", "values"]
    ):
        if mode == "debug" and event["type"] == "task_result":
            print(f"  superstep {event['step']}: {event['payload']['name']} done")
        if mode == "values":
            final_state = event

    print("\nnotes:", final_state["notes"])
    print("reply:", final_state["reply"])
