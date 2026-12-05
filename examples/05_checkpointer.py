"""
05 - CHECKPOINTER: saving progress (memory).

Analogy: SAVE GAME. After every level, the game saves.
If you quit, you load the save and continue from the same spot.

How:
  - Pass a checkpointer when compiling: builder.compile(checkpointer=...)
  - Pass a thread_id when running. thread_id = "which save slot".
  - Same thread_id  -> continues the SAME conversation.
  - New thread_id   -> a fresh, separate conversation.

InMemorySaver keeps saves in RAM (good for learning).
In production you use a database saver (e.g. Postgres or SQLite packages).

Run:  python examples/05_checkpointer.py
"""
import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END


class ChatState(TypedDict):
    messages: Annotated[list[str], operator.add]


def support_agent(state: ChatState) -> dict:
    last = state["messages"][-1]
    turn = len(state["messages"]) // 2 + 1
    return {"messages": [f"agent (turn {turn}): got '{last}'"]}


builder = StateGraph(ChatState)
builder.add_node("agent", support_agent)
builder.add_edge(START, "agent")
builder.add_edge("agent", END)

graph = builder.compile(checkpointer=InMemorySaver())

if __name__ == "__main__":
    alice = {"configurable": {"thread_id": "alice"}}
    bob = {"configurable": {"thread_id": "bob"}}

    graph.invoke({"messages": ["user: my app crashes"]}, alice)
    graph.invoke({"messages": ["user: still crashing!"]}, alice)  # remembers turn 1
    graph.invoke({"messages": ["user: hello"]}, bob)              # separate slot

    print("Alice's thread:")
    for m in graph.get_state(alice).values["messages"]:
        print("  ", m)

    print("\nBob's thread:")
    for m in graph.get_state(bob).values["messages"]:
        print("  ", m)

    # Time travel: every step was saved. List the saved snapshots.
    print("\nAlice's saved checkpoints (newest first):")
    for snap in graph.get_state_history(alice):
        print(f"   next={snap.next}  messages={len(snap.values.get('messages', []))}")
