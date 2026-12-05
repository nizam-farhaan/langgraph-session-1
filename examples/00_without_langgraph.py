"""
00 - THE PROBLEM: building the ticket bot with plain Python.

Goal: feel the pain BEFORE we learn the tool.

Run:  python examples/00_without_langgraph.py

Watch for these problems (write them on the board):
  1. Flow is hidden inside if/else - you can't SEE the workflow.
  2. Retry loop is hand-written - easy to get infinite loops.
  3. No PAUSE - we can't stop, wait hours for a manager, and continue.
  4. No MEMORY - if the program crashes, all progress is lost.
  5. Hard to change - adding one step means editing everything.
"""
from helpers import SAMPLE_TICKETS, fake_classify


def handle_ticket(ticket: str) -> str:
    category = fake_classify(ticket)

    attempts = 0
    while True:                                   # problem 2: manual loop
        attempts += 1
        reply = f"[{category}] Draft #{attempts}: we are on it!"
        if attempts >= 2:                         # pretend quality check
            break

    if category == "refund":                      # problem 1: hidden flow
        # problem 3: we need a manager... but we can't pause here.
        # input() blocks the WHOLE program. In a web app this is impossible.
        approved = True  # we just fake it
        if not approved:
            return "Refund rejected."

    return reply                                  # problem 4: nothing saved


if __name__ == "__main__":
    for name, ticket in SAMPLE_TICKETS.items():
        print(f"{name:8} -> {handle_ticket(ticket)}")
