# LangGraph Interview Q&A (Session 1)

**1. What is LangGraph and why use it over a simple chain?**
It is a library for building LLM workflows as graphs: nodes (steps) joined by edges (paths), sharing one state. Unlike a linear chain, it supports **branching, loops, persistence and human-in-the-loop**. Agents need loops (think, act, observe, repeat), and chains cannot loop.

**2. What is state, and what is a reducer?**
State is the shared data every node reads and updates, defined as a `TypedDict`. A node returns a partial update. By default the update overwrites the old value. A **reducer** (for example `Annotated[list, operator.add]`) changes how the update merges, such as appending messages instead of replacing them.

**3. Difference between a normal edge and a conditional edge?**
A normal edge always goes from A to B. A conditional edge calls a **router function** at runtime, which reads the state and returns the name of the next node. Routing, loops and agent decisions are built from conditional edges.

**4. How do you stop an agent from looping forever?**
Two layers: (a) a business rule in the state, such as `max_attempts`, checked by the router; (b) LangGraph's `recursion_limit`, which raises `GraphRecursionError` when a run takes too many steps.

**5. What does a checkpointer do? What is a thread_id?**
It saves the state after every step. That gives you memory across turns, crash recovery, time travel (state history) and the ability to pause. `thread_id` identifies the conversation or save slot, so each user or session keeps separate state. Use `InMemorySaver` for development and a database-backed saver in production.

**6. How does human-in-the-loop work in LangGraph?**
A node calls `interrupt(payload)`. The graph pauses, the state is saved by the checkpointer, and the caller receives the payload under `__interrupt__`. Later you resume with `graph.invoke(Command(resume=value), config)` using the **same thread_id**. Then `interrupt()` returns `value`, and the node continues.

**7. Can you use interrupt without a checkpointer? Why or why not?**
No. Pausing means saving progress and continuing later, possibly in a different process. Without a checkpointer there is no saved state to resume from.

**8. Gotcha: what happens to code before `interrupt()` when you resume?**
The node **re-runs from its start**, so code before `interrupt()` runs again. Keep side effects (emails, payments, DB writes) after the interrupt, or make them idempotent (safe to run twice).

**9. Is LangGraph an LLM framework that "thinks"?**
No. LangGraph handles **orchestration** (the flow). The intelligence comes from LLM calls inside nodes, and you can swap models without changing the graph.

**10. When would you NOT use LangGraph?**
When the flow is a straight line: one prompt, simple RAG, or a fixed 2-3 step pipeline. A graph adds complexity, so it is worth it only when there are decisions, loops, persistence or human approval.

---

### Scenario question (practice aloud)
> "Design a customer-support agent that issues refunds safely."

A strong answer mentions: state (ticket, category, reply, approval), a classify node, a conditional route by category, a draft and review loop with max attempts, an `interrupt()` before any refund, a database checkpointer per `thread_id`, and side effects only after approval.
