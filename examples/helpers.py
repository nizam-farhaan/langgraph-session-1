"""
helpers.py - shared toy pieces for every example.

Our running story: a SUPPORT TICKET BOT.
    A customer writes a ticket -> the bot classifies it -> drafts a reply
    -> (for refunds) a human manager approves -> reply is sent.

Everything here is FAKE on purpose (no LLM, no API key).
Why? So students see the FLOW clearly. The "brain" (LLM) is added only in 07.
"""

SAMPLE_TICKETS = {
    "refund": "I was charged twice for my order #123. Please refund me.",
    "bug": "The app crashes every time I click the login button.",
    "general": "What are your working hours on weekends?",
}


def fake_classify(text: str) -> str:
    """Pretend-LLM: picks a category using simple keywords."""
    text = text.lower()
    if "refund" in text or "charged" in text:
        return "refund"
    if "crash" in text or "error" in text or "bug" in text:
        return "bug"
    return "general"


def show_graph(graph) -> None:
    """Print the graph as a Mermaid diagram.
    Paste the output into https://mermaid.live to see the picture."""
    print("\n----- Graph (paste into mermaid.live) -----")
    print(graph.get_graph().draw_mermaid())
