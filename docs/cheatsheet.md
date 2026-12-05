# LangGraph Cheat Sheet (Session 1)

## The 3-step recipe
```python
from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class State(TypedDict):          # 1. define the state
    text: str

def my_node(state: State) -> dict:
    return {"text": state["text"].upper()}   # return only the changes

builder = StateGraph(State)
builder.add_node("my_node", my_node)         # 2. add nodes
builder.add_edge(START, "my_node")           # 3. connect edges
builder.add_edge("my_node", END)
graph = builder.compile()

graph.invoke({"text": "hi"})                 # {'text': 'HI'}
```

## One concept, one line
| Concept | Analogy | Code |
|---|---|---|
| State | Patient file | `class State(TypedDict)` |
| Reducer | Append instead of overwrite | `Annotated[list, operator.add]` |
| Node | Department | `add_node("name", fn)` |
| Edge | Hallway sign | `add_edge("a", "b")` |
| Conditional edge | Triage nurse | `add_conditional_edges("a", router)` |
| Loop | Rewrite the essay | Router returns an earlier node |
| Loop safety | Emergency brake | `{"recursion_limit": 25}` |
| Checkpointer | Save game | `compile(checkpointer=InMemorySaver())` |
| Thread | Save slot | `{"configurable": {"thread_id": "u1"}}` |
| Pause | Manager's desk | `interrupt(payload)` |
| Resume | Manager signs | `invoke(Command(resume=x), config)` |

## Imports
```python
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command
from langgraph.errors import GraphRecursionError
```

## Inspect and debug
```python
print(graph.get_graph().draw_mermaid())   # paste into mermaid.live
graph.get_state(config)                   # current state + next node
graph.get_state_history(config)           # all saved snapshots
```

## Remember these 5
1. A node returns **only the changed keys**.
2. A router **decides**; it does not change state.
3. Every loop needs an **exit**.
4. HITL **needs a checkpointer** and the **same thread_id**.
5. A resumed node **re-runs from its start**, so put side effects after `interrupt()`.
