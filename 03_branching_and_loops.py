r"""
03 - BRANCHING AND LOOPS: the graph decides what runs next.

Solves PROBLEM 2 (hand-written loop) and PROBLEM 4 (hidden flow) from 01.

  CONDITIONAL EDGE - a function that reads the state and returns the NAME of
                     the next node. It decides; it does not change the state.
  LOOP             - a conditional edge that points back to an earlier node.
  RECURSION LIMIT  - LangGraph stops any run after N steps (default 25),
                     so a broken loop cannot run forever.

    START -> classify --bug-----> log_bug --> draft --> review --GOOD--> END
                      \--other--------------> draft      |
                                                ^--BAD---/   (max 3 tries)

Run:  python 03_branching_and_loops.py
"""
from typing import Literal, TypedDict

from langgraph.errors import GraphRecursionError
from langgraph.graph import StateGraph, START, END

from llm import ask_gemini

MAX_ATTEMPTS = 3
MAX_WORDS = 50


class TicketState(TypedDict):
    ticket: str
    category: str
    bug_id: str
    reply: str
    feedback: str
    attempts: int
    passed_review: bool


# ---------- nodes ----------
def classify(state: TicketState) -> dict:
    answer = ask_gemini(
        "Classify this support ticket. Answer with one word: refund, bug or general.\n"
        f"Ticket: {state['ticket']}"
    ).lower().strip(" .")
    category = answer if answer in {"refund", "bug", "general"} else "general"
    print(f"  classify -> {category}")
    return {"category": category}


def log_bug(state: TicketState) -> dict:
    # Only bug tickets reach this node. In real life: create a Jira/GitHub issue.
    print("  log_bug  -> filed bug report BUG-101")
    return {"bug_id": "BUG-101"}


def draft(state: TicketState) -> dict:
    n = state["attempts"] + 1
    prompt = (
        f"You are a customer support agent. Reply to this {state['category']} ticket.\n"
        "Rules: at most 3 sentences, polite, say what happens next, "
        "sign off as 'Support Team', no placeholders like [Name].\n"
        "Do not invent facts such as opening hours, prices or dates.\n"
        f"Ticket: {state['ticket']}\n"
    )
    if state.get("bug_id"):
        prompt += f"Mention the bug report number {state['bug_id']}.\n"
    if state.get("feedback"):
        prompt += f"Your previous draft was rejected. Fix this: {state['feedback']}\n"
    reply = ask_gemini(prompt)
    print(f"  draft #{n} ({len(reply.split())} words): {reply}")
    return {"reply": reply, "attempts": n}


def review(state: TicketState) -> dict:
    # Rule 1 is checked in plain Python: a node does not have to call an LLM.
    words = len(state["reply"].split())
    if words > MAX_WORDS:
        feedback = f"Too long: {words} words. Rewrite it in at most {MAX_WORDS - 15} words."
        print(f"  review   -> BAD: {feedback}")
        return {"passed_review": False, "feedback": feedback}

    # Rule 2 needs judgement, so we ask Gemini.
    verdict = ask_gemini(
        "Does this support reply tell the customer what happens next?\n"
        "Be lenient: any next step counts (e.g. 'we are investigating', 'we will email you').\n"
        "Answer exactly GOOD, or BAD: <one short sentence on what to fix>.\n"
        f"Reply: {state['reply']}"
    )
    print(f"  review   -> {verdict}")
    good = verdict.upper().startswith("GOOD")
    return {"passed_review": good, "feedback": "" if good else verdict}


# ---------- routers (used by conditional edges) ----------
def route_by_category(state: TicketState) -> Literal["log_bug", "draft"]:
    return "log_bug" if state["category"] == "bug" else "draft"


def retry_or_finish(state: TicketState) -> Literal["draft", "__end__"]:
    if state["passed_review"] or state["attempts"] >= MAX_ATTEMPTS:
        return END       # the exit: every loop needs one
    return "draft"       # the loop: go back and try again


# ---------- wiring ----------
builder = StateGraph(TicketState)
builder.add_node("classify", classify)
builder.add_node("log_bug", log_bug)
builder.add_node("draft", draft)
builder.add_node("review", review)

builder.add_edge(START, "classify")
builder.add_conditional_edges("classify", route_by_category)   # branch
builder.add_edge("log_bug", "draft")
builder.add_edge("draft", "review")
builder.add_conditional_edges("review", retry_or_finish)       # loop

graph = builder.compile()


# ---------- the safety net: a loop with no exit (no LLM calls) ----------
class CounterState(TypedDict):
    count: int


def spin(state: CounterState) -> dict:
    return {"count": state["count"] + 1}


def broken_router(state: CounterState) -> Literal["spin"]:
    return "spin"  # BUG: never returns END


broken = StateGraph(CounterState)
broken.add_node("spin", spin)
broken.add_edge(START, "spin")
broken.add_conditional_edges("spin", broken_router)
broken_graph = broken.compile()


if __name__ == "__main__":
    print("Graph diagram (paste into https://mermaid.live):")
    print(graph.get_graph().draw_mermaid())

    for ticket in [
        "The app crashes every time I click Login.",
        "What are your opening hours on weekends?",
    ]:
        print(f"\nTICKET: {ticket}")
        result = graph.invoke({"ticket": ticket, "attempts": 0})
        print(f"FINAL after {result['attempts']} attempt(s):\n{result['reply']}")

    print("\nA loop with no exit:")
    try:
        broken_graph.invoke({"count": 0}, {"recursion_limit": 10})
    except GraphRecursionError:
        print("  GraphRecursionError: LangGraph stopped it after 10 steps")
