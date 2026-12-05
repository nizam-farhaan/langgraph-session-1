# LangGraph Session 1: State, Nodes, Edges and Human-in-the-Loop

Learn **what LangGraph is, why it exists, and how it works** through one small story: a **support-ticket bot**.

> A customer writes a ticket. The bot classifies it, drafts a reply, improves it, asks a manager before any refund, and then sends it.

Every example runs **offline, with no API key**. The "AI" is faked on purpose so the **flow** is easy to see. Example 07 can use a real LLM if you want.

---

## How to run

```bash
git clone <this-repo-url>
cd langgraph-session-1
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cd examples
python 00_without_langgraph.py
```

Each example prints its graph as Mermaid text. Paste it into **https://mermaid.live** to see the diagram.

---

## Learning path

| # | File | Concept | Analogy |
|---|---|---|---|
| 00 | `00_without_langgraph.py` | **The problem**: plain Python gets messy | A straight road with no turns |
| 01 | `01_state.py` | **State** and **reducers** | Patient file passed between departments |
| 02 | `02_nodes_and_edges.py` | **Nodes** and **edges** | Departments and hallway signs |
| 03 | `03_conditional_edges.py` | **Conditional edges** (branching) | Triage nurse |
| 04 | `04_loops.py` | **Loops** and the recursion limit | Rewriting an essay until it passes |
| 05 | `05_checkpointer.py` | **Checkpointer**, threads, memory | Save game and save slots |
| 06 | `06_human_in_the_loop.py` | **Human-in-the-loop** (`interrupt`) | Manager's signature on a refund |
| 07 | `07_full_ticket_bot.py` | **Everything together** (+ optional LLM) | The full hospital |

Read the full concept notes in **[docs/concepts.md](docs/concepts.md)**.

---

## The big picture

```
            +----------------------- STATE (shared file) -----------------------+
            |                                                                    |
  START --> classify --> draft --(loop until good)--> approval (PAUSE) --> send --> END
                           ^                |            ^
                           +----------------+            +-- human resumes with Command(resume=...)

  Checkpointer saves the state after every step, per thread_id.
```

**LLM = the brain. LangGraph = the flow that decides what happens next.**

---

## Folder structure

```
langgraph-session-1/
├── README.md               <- start here
├── requirements.txt
├── docs/
│   ├── concepts.md         <- deep teaching notes (problem, analogy, how, mistakes)
│   ├── cheatsheet.md       <- 1-page revision
│   └── interview_qa.md     <- 10 interview questions + a scenario
├── examples/
│   ├── helpers.py          <- sample tickets + fake classifier
│   └── 00 ... 07           <- one concept per file
└── tests/
    └── test_examples.py    <- checks every example works
```

---

## Optional: use a real LLM in example 07

```bash
pip install langchain-google-genai
export GOOGLE_API_KEY="your-key"      # never hardcode keys in code
python examples/07_full_ticket_bot.py
```
Only the `classify` step changes. The graph stays the same.

---

## Try it yourself

1. **01**: Remove the reducer from `log`. What changes, and why?
2. **03**: Add a `"shipping"` category that routes to a new `shipping_team` node.
3. **04**: Set `MAX_ATTEMPTS = 1`. How many drafts run?
4. **05**: Add a third user, `"carol"`, and show that her thread is separate.
5. **06**: Answer `no` to the manager. Then add an "edit" option where the manager rewrites the reply.

## Run the tests

```bash
pytest -q
```

Tested with `langgraph==1.2.25`, Python 3.10+.
