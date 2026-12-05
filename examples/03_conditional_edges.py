r"""
03 - CONDITIONAL EDGES: deciding the next step at runtime.

Analogy: a TRIAGE NURSE. She looks at the patient file and says
"you go to cardiology" or "you go to the pharmacy". The route is
decided while the program runs, based on the state.

How:
  - Write a ROUTER function: state in -> name of next node out.
  - Register it with add_conditional_edges(from_node, router).

                      /-> refund_team -\
    START -> classify --> tech_team  ----> END
                      \-> faq_bot    -/

Run:  python examples/03_conditional_edges.py
"""
from typing import Literal, TypedDict

from langgraph.graph import StateGraph, START, END
from helpers import SAMPLE_TICKETS, fake_classify, show_graph


class TicketState(TypedDict):
    ticket: str
    category: str
    reply: str


def classify(state: TicketState) -> dict:
    return {"category": fake_classify(state["ticket"])}


def refund_team(state: TicketState) -> dict:
    return {"reply": "Billing team: we'll check your duplicate charge."}


def tech_team(state: TicketState) -> dict:
    return {"reply": "Tech team: we've logged the crash for engineers."}


def faq_bot(state: TicketState) -> dict:
    return {"reply": "FAQ bot: we're open 10am-4pm on weekends."}


# ROUTER: does NOT change state. It only returns WHERE to go next.
# The Literal type hint lets LangGraph draw the possible paths.
def route(state: TicketState) -> Literal["refund_team", "tech_team", "faq_bot"]:
    return {
        "refund": "refund_team",
        "bug": "tech_team",
    }.get(state["category"], "faq_bot")


builder = StateGraph(TicketState)
builder.add_node("classify", classify)
builder.add_node("refund_team", refund_team)
builder.add_node("tech_team", tech_team)
builder.add_node("faq_bot", faq_bot)

builder.add_edge(START, "classify")
builder.add_conditional_edges("classify", route)   # <- the branch
for team in ["refund_team", "tech_team", "faq_bot"]:
    builder.add_edge(team, END)

graph = builder.compile()

if __name__ == "__main__":
    show_graph(graph)
    print()
    for name, ticket in SAMPLE_TICKETS.items():
        out = graph.invoke({"ticket": ticket})
        print(f"{name:8} -> {out['reply']}")
