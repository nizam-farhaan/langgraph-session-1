"""
01 - THE PROBLEM: a support-ticket bot in plain Python.

What the bot must do:
  1. Classify the ticket as refund, bug or general.     (LLM call)
  2. Draft a reply.                                       (LLM call)
  3. Review the reply. If it is not good, draft again.  (a loop)
  4. Refunds need a manager's approval before sending.  (a pause)
  5. If the program stops, continue where it left off.  (saved progress)

Steps 1 and 2 are easy in plain Python.
Steps 3, 4 and 5 are where it gets hard. Look for the PROBLEM comments.

Run:  python 01_the_problem.py
"""
import json
from pathlib import Path

from llm import ask_gemini

TICKET = "I was charged twice for order #123. Please refund me."
SAVE_FILE = Path("progress.json")
MAX_ATTEMPTS = 3


# ---------- The LLM steps: these are fine ----------

def classify(ticket: str) -> str:
    answer = ask_gemini(
        "Classify this support ticket. Answer with one word: refund, bug or general.\n"
        f"Ticket: {ticket}"
    ).lower().strip(" .")
    return answer if answer in {"refund", "bug", "general"} else "general"


def draft_reply(ticket: str, category: str) -> str:
    return ask_gemini(
        f"You are a customer support agent. Reply to this {category} ticket.\n"
        "(The reply is sent only after any refund is approved, so you may confirm it.)\n"
        "Rules: at most 3 sentences, polite, say what happens next, "
        "sign off as 'Support Team', no placeholders like [Name].\n"
        f"Ticket: {ticket}"
    )


def is_good(reply: str) -> bool:
    verdict = ask_gemini(
        "You review support replies. Answer only GOOD or BAD.\n"
        "GOOD means the reply is polite and tells the customer what happens next.\n"
        f"Reply: {reply}"
    )
    return verdict.upper().startswith("GOOD")


# ---------- The workflow: this is where it gets messy ----------

def save(progress: dict) -> None:
    SAVE_FILE.write_text(json.dumps(progress, indent=2))


def load() -> dict:
    return json.loads(SAVE_FILE.read_text()) if SAVE_FILE.exists() else {}


def handle_ticket(ticket: str) -> str:
    # PROBLEM 1 - Saving progress is all manual.
    # After every step we must save, and on start-up we must work out
    # which steps are already done. Every step needs an "if not done yet" check.
    # See progress.example.json for what the saved file looks like mid-run.
    progress = load()
    if progress.get("ticket") != ticket:
        progress = {"ticket": ticket}

    if "category" not in progress:
        progress["category"] = classify(ticket)
        save(progress)
    print("category:", progress["category"])

    # PROBLEM 2 - The retry loop is hand-written.
    # The counter, the exit rule and the "draft again" path are all ours to
    # get right. Forget the counter and this loops (and bills you) forever.
    if "reply" not in progress:
        attempts = 0
        while True:
            attempts += 1
            reply = draft_reply(ticket, progress["category"])
            print(f"draft #{attempts}: {reply}")
            if is_good(reply) or attempts >= MAX_ATTEMPTS:
                break
        progress["reply"] = reply
        save(progress)

    # PROBLEM 3 - We cannot really pause.
    # input() freezes the whole program until someone types.
    # In a web app or chat bot there is no terminal, and the manager may
    # answer hours later. We would need a database, a job queue, and code
    # that restarts this function from the middle.
    if progress["category"] == "refund" and "approved" not in progress:
        answer = input("\nManager, approve this refund? (yes/no): ").strip().lower()
        progress["approved"] = answer == "yes"
        save(progress)

    # PROBLEM 4 - The flow is hidden.
    # The real workflow (classify -> draft -> review -> approve -> send) is
    # scattered across ifs and loops. You cannot see it or draw it, and
    # adding one step means editing this whole function.
    SAVE_FILE.unlink()  # finished: delete the saved progress
    if progress.get("approved") is False:
        return "Sorry, your refund request was declined."
    return progress["reply"]


if __name__ == "__main__":
    print("\nFinal reply:", handle_ticket(TICKET))
