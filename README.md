# LangGraph Session 1: What It Is and Why It Exists

This session answers four questions:

1. What problem does LangGraph solve?
2. Why is that problem hard in plain Python?
3. How does LangGraph solve it?
4. When should you *not* use it?

We use one example throughout: a **support-ticket bot** that calls Google's Gemini API.

---

## Setup

```bash
git clone <this-repo-url>
cd langgraph-session-1
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Add your Gemini API key (free at https://aistudio.google.com/apikey):

1. Copy `.env.example` to a new file called `.env`
2. Replace `paste-your-key-here` with your key

`llm.py` reads the key from `.env`. The `.env` file is listed in `.gitignore`, so the key is never committed. **Never paste an API key directly into a `.py` file.**

Run every example from the project folder, for example `python 01_the_problem.py`.

> **Free-tier limit:** about 15 Gemini requests per minute. If you hit it, the examples print `waiting Ns and retrying...` and carry on by themselves.

> **Seeing the diagrams:** GitHub shows the diagrams in this file automatically. In VS Code, install the *Markdown Preview Mermaid Support* extension, then open the preview (`Ctrl+Shift+V`).

---

## Part 1: The problem

A useful LLM app is rarely a single prompt. Our support bot must:

1. **Classify** the ticket: refund, bug or general
2. **Draft** a reply
3. **Review** the reply, and **draft again** if it is not good enough
4. **Wait for a manager** to approve any refund
5. **Not lose progress** if the program stops

```mermaid
flowchart TD
    T([Ticket arrives]) --> C[Classify with Gemini]
    C --> D[Draft a reply]
    D --> R{Good enough?}
    R -- "no, try again (max 3)" --> D
    R -- yes --> Q{Refund?}
    Q -- yes --> M["Wait for the manager<br/>(hours?)"]
    Q -- no --> S([Send reply])
    M --> S
```

Steps 1 and 2 are just function calls. Steps 3 to 5 (the loop, the wait, and not losing progress) are the hard part. They are about **controlling the flow**, not about the LLM.

**Run:** `python 01_the_problem.py`

**Look at the four `PROBLEM` comments in the code:**

| # | Problem | Why it hurts |
|---|---|---|
| 1 | Saving progress is manual | Every step needs "save" and "is this already done?" code |
| 2 | The retry loop is hand-written | Forget the counter and it loops forever, paying for every LLM call |
| 3 | You cannot really pause | `input()` freezes the program. A web app has no terminal, and a manager may answer hours later |
| 4 | The flow is hidden | The diagram above exists only in your head. In the code it is scattered across `if`s and `while`s |

**What the hand-made save file looks like.** `01` writes `progress.json` after every step. [`progress.example.json`](progress.example.json) shows it for a run stopped at the manager question:

```json
{
  "ticket": "I was charged twice for order #123. Please refund me.",
  "category": "refund",
  "reply": "We apologize for being charged twice for order #123, ... Support Team"
}
```

`category` and `reply` are saved, but there is no `approved` key yet. On the next run, `01` sees which keys exist, skips `classify` and drafting, and asks the manager again. Each key is added by hand-written `save()` and `if "x" not in progress` code. (Try it: press `Ctrl+C` at the manager prompt, then run `01` again.)

None of these are LLM problems. They are **workflow** problems, and every agent or multi-step LLM app runs into them.

---

## Part 2: What LangGraph is

> **LangGraph is a Python library for building LLM workflows as a graph: steps (nodes) connected by paths (edges), all sharing one state. It has built-in support for branching, loops, saving progress and pausing for a human.**

What it is **not**:
- **Not an LLM.** It does not think. Your nodes call the LLM (here, Gemini) with normal Python.
- **Not LangChain.** It is made by the same company, but you don't need LangChain to use it. This repo uses Google's own SDK.
- **Not always needed.** For one prompt, or a fixed 2-3 step pipeline, plain Python is simpler.

How each problem from Part 1 is solved:

| Problem | LangGraph feature | Example |
|---|---|---|
| Hidden flow | Graph of nodes and edges you can print as a diagram | 02 |
| Hand-written branching and loops | Conditional edges + recursion limit | 03 |
| Manual saving | Checkpointer | 04 |
| Cannot pause | `interrupt()` and `Command(resume=...)` | 04 |

---

## Part 3: Your first graph (state, nodes, edges)

**Run:** `python 02_first_graph.py`

This is the most important part. Every later example uses the same three building blocks.

| Part | What it is | Code |
|---|---|---|
| **State** | One dictionary shared by every step. You declare its keys with a `TypedDict`. | `class TicketState(TypedDict)` |
| **Node** | A Python function. It receives the state and returns **only the keys it changed**. | `builder.add_node("classify", classify)` |
| **Edge** | A fixed connection: after node A, run node B. | `builder.add_edge("classify", "draft_reply")` |

`START` and `END` mark where the graph begins and ends.

### The graph

```mermaid
flowchart LR
    S([START]) --> C[classify] --> D[draft_reply] --> E([END])
```

### What happens to the state when you call `graph.invoke(...)`

```mermaid
flowchart LR
    S0["<b>Input</b><br/>ticket: 'The app crashes...'"]
    S1["<b>After classify</b><br/>ticket: 'The app crashes...'<br/>category: 'bug'<br/>log: ['classified as bug']"]
    S2["<b>After draft_reply</b><br/>ticket: 'The app crashes...'<br/>category: 'bug'<br/>reply: 'We are sorry...'<br/>log: ['classified as bug',<br/>'drafted a reply']"]
    S0 -->|"classify returns<br/>category, log"| S1
    S1 -->|"draft_reply returns<br/>reply, log"| S2
```

Read it top to bottom:
1. You pass in only the ticket.
2. `classify` reads `ticket`, calls Gemini, and returns `{"category": "bug", "log": [...]}`. LangGraph **merges** that into the state. It does not replace the whole dict.
3. `draft_reply` reads `ticket` and `category`, and returns `{"reply": ..., "log": [...]}`.
4. `invoke()` returns the final state (the last box).

### Building it, in 3 steps

```python
builder = StateGraph(TicketState)              # 1. say what the state looks like
builder.add_node("classify", classify)         # 2. add the steps
builder.add_node("draft_reply", draft_reply)
builder.add_edge(START, "classify")            # 3. connect them
builder.add_edge("classify", "draft_reply")
builder.add_edge("draft_reply", END)
graph = builder.compile()                      # check the wiring, get a runnable graph
result = graph.invoke({"ticket": "..."})
```

### Reducers

By default, when a node returns a key, the new value **replaces** the old one. A **reducer** changes that rule. `log: Annotated[list[str], operator.add]` means "append new items to the list." That is why `log` ends with **both** entries.

**Try it:** change `log` to plain `list[str]` and run again. Only `['drafted a reply']` is left.

**Notice:** the program prints the graph as Mermaid text. LangGraph can draw your workflow for you, so the flow is no longer hidden.

---

## Part 4: Branching and loops

**Run:** `python 03_branching_and_loops.py`

```mermaid
flowchart TD
    S([START]) --> C[classify]
    C -.->|"bug"| L[log_bug]
    C -.->|"refund / general"| D[draft]
    L --> D
    D --> R[review]
    R -.->|"BAD and attempts < 3"| D
    R -.->|"GOOD, or 3 attempts used"| E([END])
```

Solid arrows are normal edges. Dotted arrows are **conditional edges**: a function decides which one to take at runtime.

| Concept | What it is |
|---|---|
| **Conditional edge** | A function (a "router") that reads the state and returns the **name of the next node**. It decides; it does not change the state. Registered with `add_conditional_edges(node, router)`. |
| **Branching** | `route_by_category` sends bug tickets through `log_bug` first; other tickets go straight to `draft`. |
| **Loop** | `retry_or_finish` returns `"draft"` to try again, or `END` when the review passes or after `MAX_ATTEMPTS`. |
| **Recursion limit** | LangGraph stops any run after a fixed number of steps (default 25) and raises `GraphRecursionError`. A safety net for loops with a bug. |

How the review works:
- Rule 1 is checked in **plain Python**: the reply must be at most 50 words. A node does not have to call an LLM.
- Rule 2 is checked by **Gemini**: does the reply tell the customer what happens next?
- When a draft is rejected, the reason is saved in the state as `feedback`, and the next draft uses it.

**Notice:**
- The bug ticket usually takes 2 drafts (the first is too long). The general ticket usually passes first time. Same graph, different paths.
- The last part of the file runs a loop with **no exit**. LangGraph stops it after 10 steps instead of running forever.
- Compare with Problem 2 in `01`: the exit rule now sits in one small function.

---

## Part 5: Memory and human approval

**Run it in two steps:**
```bash
python 04_memory_and_approval.py        # classifies, drafts, then PAUSES and exits
python 04_memory_and_approval.py yes    # a brand-new process resumes it (or: no)
python 04_memory_and_approval.py reset  # optional: delete the saved run
```

```mermaid
flowchart LR
    S([START]) --> C[classify] --> D[draft]
    D -.->|"refund"| A["approval<br/>interrupt() pauses here"]
    D -.->|"bug / general"| X[send]
    A --> X --> E([END])
```

What happens across the two runs:

```mermaid
sequenceDiagram
    participant R1 as Run 1
    participant DB as tickets.db
    participant R2 as Run 2 (yes)
    R1->>DB: save after classify
    R1->>DB: save after draft
    R1->>DB: interrupt() in approval, save
    Note over R1: program exits
    Note over R1,R2: minutes or hours pass
    R2->>DB: load thread ticket-123
    Note over DB,R2: approval runs again,<br/>interrupt() returns "yes"
    R2->>DB: save after approval
    R2->>DB: save after send
```

| Concept | What it is |
|---|---|
| **Checkpointer** | Saves the full state after every step, automatically. We use `SqliteSaver`, which writes to `tickets.db`. `InMemorySaver` also exists, but it forgets everything when Python exits. |
| **Thread** | `{"configurable": {"thread_id": "ticket-123"}}`. The id of one saved run. Same id means continue it; a new id means start fresh. One thread per ticket, user or conversation. |
| **`interrupt(value)`** | Stops the graph inside a node and saves it. `value` is what the human is shown. |
| **`Command(resume=x)`** | Continues a paused thread: `graph.invoke(Command(resume="yes"), config)`. Inside the node, `interrupt()` now returns `"yes"`. |

**Notice:**
- The first run **exits completely**. The second run is a new Python process, and it continues from the pause. That is what a real app needs: a manager can click "approve" in a web page hours later.
- There is no "is this step done?" code anywhere. Compare with Problem 1 in `01`.
- At the end it prints every saved checkpoint. You can load any of them, which is called **time travel**.
- If run 1 is stopped halfway (for example, a crash), running it again continues from the last save instead of starting over.

**Two rules to remember:**
1. `interrupt()` **requires a checkpointer**, because pausing means saving.
2. When resumed, the node **runs again from its first line**. Keep LLM calls and side effects (emails, payments) out of the code *before* `interrupt()`.

---

## Part 6: How a graph actually runs (supersteps and parallel nodes)

**Run:** `python 05_parallel_and_supersteps.py`

```mermaid
flowchart LR
    S([START])
    subgraph SS1 ["Superstep 1: run in parallel"]
        A[check_sentiment]
        B[check_urgency]
    end
    subgraph SS2 ["Superstep 2"]
        D[draft_reply]
    end
    S --> A
    S --> B
    A --> D
    B --> D
    D --> E([END])
```

LangGraph runs a graph in **rounds called supersteps**. In each superstep it:

1. Finds every node that is ready to run.
2. Runs them, **in parallel** if there is more than one.
3. Waits for all of them to finish, then applies all their updates to the state together.

Why this matters:
- Nodes in the same superstep **don't see each other's updates**. They all read the state from the start of the round.
- A **checkpoint is saved after each superstep**, so that is the point you can resume from.
- The **recursion limit counts supersteps**, not individual nodes.

Every earlier example also ran in supersteps. They just had one node per superstep.

| Concept | What it is |
|---|---|
| **Fan-out** | One node (here `START`) has edges to several nodes. They run in the same superstep. |
| **Fan-in** | `add_edge(["check_sentiment", "check_urgency"], "draft_reply")`: `draft_reply` waits until **both** are done. |
| **Reducers with parallel nodes** | Both checks write to `notes` in the same superstep. Without a reducer, LangGraph cannot choose which value wins and raises `InvalidUpdateError`. **Try it:** remove the `Annotated[...]`. |
| **Streaming** | `graph.stream(...)` returns events as the graph runs, instead of only the final result. `stream_mode="debug"` includes the superstep number. |

**Notice:** both Gemini calls start at the same timestamp (`0.0s`) and are labelled superstep 1. `draft_reply` runs in superstep 2 and sees both notes.

---

## Part 7: When NOT to use LangGraph

| Your app | Use |
|---|---|
| One prompt in, one answer out | A plain function call |
| A fixed 2-3 step pipeline, no decisions | Plain Python |
| Branching, loops, retries | LangGraph is a good fit |
| Pausing for a human, resuming later | LangGraph is a strong fit |
| Long-running work that must survive crashes | LangGraph is a strong fit |

The rule of thumb: if you are about to write your own save/resume code, retry counters and state-machine `if`s, reach for LangGraph.

---

## Cheatsheet

```python
from typing import Annotated, TypedDict
import operator
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command

class State(TypedDict):                                  # 1. state
    text: str
    log: Annotated[list[str], operator.add]              #    reducer: append

def my_node(state: State) -> dict:                       # 2. node
    return {"text": state["text"].upper(), "log": ["upper"]}

builder = StateGraph(State)
builder.add_node("my_node", my_node)
builder.add_edge(START, "my_node")                       # 3. edges
builder.add_edge("my_node", END)
graph = builder.compile(checkpointer=InMemorySaver())    # 4. compile

config = {"configurable": {"thread_id": "1"}}
graph.invoke({"text": "hi", "log": []}, config)          # 5. run
```

| Task | Code |
|---|---|
| Branch / loop | `builder.add_conditional_edges("node", router_fn)` |
| Run in parallel | `add_edge(START, "a")` and `add_edge(START, "b")` |
| Wait for several nodes | `add_edge(["a", "b"], "c")` |
| Pause | `answer = interrupt({"question": "..."})` |
| Resume | `graph.invoke(Command(resume="yes"), config)` |
| Limit steps | `graph.invoke(inputs, {"recursion_limit": 10})` |
| Current state | `graph.get_state(config)` (`.values`, `.next`, `.interrupts`) |
| All saved checkpoints | `graph.get_state_history(config)` |
| Stream progress | `for event in graph.stream(inputs): ...` |
| Draw the graph | `print(graph.get_graph().draw_mermaid())` |

---

## Glossary

| Term | Meaning |
|---|---|
| **State** | The shared dictionary every node reads and updates. |
| **Node** | A function that takes the state and returns the keys it changed. |
| **Edge** | A fixed "after A, run B" connection. |
| **Conditional edge** | A function that returns the name of the next node, based on the state. |
| **Router** | The function used by a conditional edge. |
| **START / END** | Built-in markers for the entry and exit of the graph. |
| **Compile** | Checks the graph's wiring and returns a runnable graph. |
| **Reducer** | The rule for merging a node's update into a state key. Default: replace. |
| **Channel** | LangGraph's internal name for a state key. Appears in error messages. |
| **Superstep** | One round of execution: all ready nodes run (in parallel), then their updates are applied together. |
| **Fan-out / fan-in** | One node leading to several parallel nodes / one node waiting for several. |
| **Recursion limit** | Maximum number of supersteps in one run (default 25). |
| **Checkpointer** | Saves the state after every superstep (`InMemorySaver`, `SqliteSaver`, Postgres). |
| **Checkpoint** | One saved snapshot of the state. |
| **Thread / `thread_id`** | The id that groups the checkpoints of one run or conversation. |
| **Interrupt** | `interrupt()` pauses the graph inside a node until it is resumed. |
| **`Command`** | `Command(resume=x)` resumes after an interrupt. A node can also `return Command(update={...}, goto="node")` to update the state and choose the next node in one step. |
| **Streaming** | `graph.stream()` returns events while the graph runs, instead of only at the end. |
| **Time travel** | Loading or re-running from an earlier checkpoint, using `get_state_history()`. |
| **Durable execution** | A run that survives crashes and long pauses, because every step is checkpointed. |
| **`Send`** | Starts a node once per item when the number of parallel tasks is only known at runtime. Example: a ticket with 3 separate issues, answered by 3 parallel runs of the same node. |
| **Subgraph** | A compiled graph used as a node inside a bigger graph. |
| **`MessagesState`** | A ready-made state for chat apps: a `messages` list whose reducer appends new messages. |

---

## Files

```
llm.py                          ask_gemini(prompt): the only code that calls Gemini
01_the_problem.py               the bot in plain Python, with the problems marked
progress.example.json           what 01's hand-made save file looks like mid-run
02_first_graph.py               state, nodes, edges, reducer
03_branching_and_loops.py       conditional edges, loop, recursion limit
04_memory_and_approval.py       checkpointer, thread, interrupt, Command
05_parallel_and_supersteps.py   supersteps, fan-out/fan-in, streaming
```

Tested with `langgraph==1.2.25`, `google-genai==3.7.0`, model `gemini-3.5-flash-lite`, Python 3.14.
