# LangGraph Concepts: Session 1 Teaching Notes

The running story for the whole session is a **support-ticket bot**:

> A customer writes a ticket. The bot classifies it, drafts a reply, improves the draft, asks a manager before any refund, and then sends the reply.

Each concept below solves a problem the earlier ones leave open. Teach them in this order.

---

## 1. Why LangGraph exists

### The problem
An LLM app starts out simple: prompt in, answer out. Then real requirements arrive:

| Real requirement | What a simple chain can do |
|---|---|
| "Try again if the answer is bad" | Nothing. A chain only goes forward. |
| "Refunds go to billing, bugs go to tech" | Messy if/else code |
| "Wait for a manager's approval" | Can't pause |
| "Remember what the user said yesterday" | Forgets everything |
| "Resume after the server crashes" | Starts over |

Run `00_without_langgraph.py` and point at each problem in the code.

### The analogy
- **A chain** is a straight road: A to B to C, with no turns and no going back.
- **LangGraph** is a city map: roads branch, loop back, have traffic signals (approval), and you can save your location.

### One-line definition
**LangGraph is a library for building LLM workflows as a graph: steps (nodes) connected by paths (edges), all sharing one state, with built-in saving and pausing.**

### What LangGraph is NOT
- It is **not an LLM**. It does not think. It is the *flow*; the LLM is the *brain inside a node*.
- It is **not required** for simple apps. If the flow is a straight line, a function call is enough.

> Key line for students: *"LLM = brain. LangGraph = nervous system that decides what happens next."*

---

## 2. State: the shared patient file

### The problem
Steps need to share data. If you pass variables by hand from function to function, every change breaks something.

### The analogy
In a hospital, the **patient's file** goes to every department. Each department reads it and adds its own notes. Nobody passes notes by hand.

### How it works
```python
class TicketState(TypedDict):
    ticket: str
    category: str
    log: Annotated[list[str], operator.add]   # reducer
```
1. You define the state's **shape** once, as a `TypedDict`.
2. Every node **receives** the full state.
3. Every node **returns only the keys it changed** (a partial update).
4. LangGraph **merges** the update into the state.

### Reducers: how updates merge
| Field type | What happens on update | Example |
|---|---|---|
| Plain (`category: str`) | New value **overwrites** the old one | category: "general" becomes "refund" |
| With reducer (`Annotated[list, operator.add]`) | New value is **appended** | log: ["a"] + ["b"] = ["a", "b"] |

Demo: `01_state.py`. Then remove the reducer and run it again, so students see the log lose entries.

### Common mistakes
- Returning the **whole** state from a node instead of only the changes.
- Returning a **plain string** for a reducer list field (it must be a list: `["msg"]`).
- Forgetting the reducer on a message list, so the chat history keeps getting overwritten.

---

## 3. Nodes: the departments

### The analogy
Each **department** does one job: reception, doctor, lab, billing.

### How it works
A node is **just a Python function**:
```python
def classify(state: TicketState) -> dict:
    return {"category": fake_classify(state["ticket"])}

builder.add_node("classify", classify)
```
A node can do anything: call an LLM, call an API, query a database, run plain logic.

### Good practice
- **One job per node.** Small nodes are easier to test, debug and reuse.
- Name nodes with verbs: `classify`, `draft_reply`, `send`.

---

## 4. Edges: the hallway signs

### The analogy
A sign on the wall: "After reception, go to the doctor." It is fixed and always the same.

### How it works
```python
builder.add_edge(START, "classify")
builder.add_edge("classify", "draft_reply")
builder.add_edge("draft_reply", END)
graph = builder.compile()
```
- `START` and `END` are built-in entry and exit points.
- `compile()` checks the wiring and makes the graph runnable.
- Then run it with `graph.invoke(initial_state)`.

### The 3-step recipe (write this on the board)
1. **Define the state.**
2. **Add nodes.**
3. **Connect edges, then compile.**

Demo: `02_nodes_and_edges.py`. Paste the printed Mermaid text into mermaid.live to show the picture.

---

## 5. Conditional edges: the triage nurse

### The problem
The next step depends on the data. A refund ticket and a bug ticket need different teams.

### The analogy
A **triage nurse** reads the patient file and decides where the patient goes next.

### How it works
```python
def route(state) -> Literal["refund_team", "tech_team", "faq_bot"]:
    if state["category"] == "refund":
        return "refund_team"
    ...

builder.add_conditional_edges("classify", route)
```
- The **router** function returns the **name of the next node**.
- The router only **decides**; it does **not** change state.
- The `Literal[...]` hint tells LangGraph the possible destinations, so the graph diagram shows them.

Demo: `03_conditional_edges.py`. In the diagram, dotted arrows mean conditional edges.

---

## 6. Loops: try again until it's good

### The problem
LLM output is not always good the first time. Agents need to **retry, reflect and improve**.

### The analogy
A student writes an essay, the teacher reviews it and hands it back, and the student rewrites it until it passes.

### How it works
A loop is just a conditional edge that points **back** to an earlier node:
```python
def review(state):
    if good_enough or state["attempts"] >= MAX_ATTEMPTS:
        return END
    return "draft"            # go back
```

### Every loop needs an exit
1. **Your own rule**: a max-attempts counter in the state.
2. **The safety net**: `recursion_limit` in the config. LangGraph raises `GraphRecursionError` when a run exceeds it.

Demo: `04_loops.py` shows a good loop and a broken loop that the recursion limit stops.

> Interview point: *"Cycles are the main difference between LangGraph and a linear chain. Agents are loops: think, act, observe, repeat."*

---

## 7. Checkpointer: save game

### The problem
- A conversation must **remember** earlier turns.
- A long workflow must **survive** crashes and restarts.
- Many users must each keep **separate** progress.

### The analogy
**Saving a game.** The game saves after each level. Each player has their own save slot.

### How it works
```python
graph = builder.compile(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "alice"}}
graph.invoke(input, config)
```
- The checkpointer **saves the state after every step**.
- `thread_id` is the **save slot**. The same id continues the same thread; a new id starts fresh.
- `graph.get_state(config)` shows the current state.
- `graph.get_state_history(config)` lists every saved snapshot ("time travel").

| Saver | Where saves live | Use for |
|---|---|---|
| `InMemorySaver` | RAM (lost when the program stops) | Learning and tests |
| SQLite or Postgres savers (separate packages) | A database | Production |

Demo: `05_checkpointer.py`. Alice and Bob have separate memories.

---

## 8. Human-in-the-loop: the manager's signature

### The problem
Some actions are **risky**: refunds, sending emails, deleting data. A human must approve them, and that human might reply hours later.

### The analogy
A clerk prepares a refund, puts the file on the **manager's desk**, and goes home. The next day the manager signs, and the clerk continues from exactly that point.

### How it works
```python
def manager_approval(state):
    decision = interrupt({"question": "Approve this refund?"})   # PAUSE
    return {"approved": decision == "yes"}

# first run: graph stops; result contains "__interrupt__"
graph.invoke({"ticket": ...}, config)

# later: resume on the SAME thread with the human's answer
graph.invoke(Command(resume="yes"), config)
```

### Must-know facts
1. **HITL needs a checkpointer.** Pausing means saving the state, so without a checkpointer there is nothing to resume.
2. **Resume with the same `thread_id`.**
3. **On resume, the node re-runs from its start.** `interrupt()` then returns the human's answer. Put side effects (send email, charge card) **after** the `interrupt()` call, or they run twice.

### Common HITL patterns
| Pattern | Example |
|---|---|
| Approve or reject | "Approve this refund?" |
| Edit before continuing | Human fixes the drafted email |
| Give more input | "Which order number?" |

Demo: `06_human_in_the_loop.py`. In class, ask a student to play the manager and type yes or no.

---

## 9. Putting it all together

`07_full_ticket_bot.py` uses every concept in one graph:

| Concept | Where it shows up in the bot |
|---|---|
| State + reducer | `TicketState`, with an appended `log` |
| Nodes | classify, draft, approval, send |
| Edges | START to classify to draft |
| Conditional edge | draft goes to draft, approval or send |
| Loop | draft goes back to itself until `MAX_DRAFTS` |
| Checkpointer | `InMemorySaver` |
| HITL | `interrupt()` in approval |

**Swapping the brain:** set `GOOGLE_API_KEY` and only the classify step changes. The graph does not. That is the separation students should leave with.

---

## 10. When to use LangGraph (and when not to)

| Use LangGraph when | Skip it when |
|---|---|
| The flow branches or loops | One prompt, one answer |
| You need pause or approval | A simple RAG Q&A |
| You need memory or resume | A fixed 2-3 step pipeline |
| Several agents or tools coordinate | A quick script or prototype |

> Honest point for students: *"Don't use a graph because it's trendy. Use it when your flow has decisions, loops, or waiting."*
