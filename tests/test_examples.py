"""Basic checks: every example's graph behaves as taught. Run: pytest -q"""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "examples"))

from langgraph.errors import GraphRecursionError
from langgraph.types import Command


def load(name):
    return importlib.import_module(name)


def test_state_reducer_appends():
    m = load("01_state")
    out = m.graph.invoke({"ticket": "x", "category": "", "log": []})
    assert out["category"] == "final-answer"
    assert out["log"] == ["step_a ran", "step_b ran"]


def test_linear_graph():
    m = load("02_nodes_and_edges")
    out = m.graph.invoke({"ticket": "app crash"})
    assert out["category"] == "bug"


@pytest.mark.parametrize("ticket,word", [
    ("please refund", "Billing"),
    ("it crashes", "Tech"),
    ("hours?", "FAQ"),
])
def test_routing(ticket, word):
    m = load("03_conditional_edges")
    assert word in m.graph.invoke({"ticket": ticket})["reply"]


def test_loop_exits_and_safety_net():
    m = load("04_loops")
    out = m.graph.invoke({"ticket": "x", "attempts": 0})
    assert out["attempts"] <= m.MAX_ATTEMPTS
    with pytest.raises(GraphRecursionError):
        m.bad_graph.invoke({"ticket": "x", "attempts": 0}, {"recursion_limit": 5})


def test_checkpointer_threads_are_separate():
    m = load("05_checkpointer")
    a = {"configurable": {"thread_id": "test-a"}}
    b = {"configurable": {"thread_id": "test-b"}}
    m.graph.invoke({"messages": ["user: 1"]}, a)
    m.graph.invoke({"messages": ["user: 2"]}, a)
    m.graph.invoke({"messages": ["user: hi"]}, b)
    assert len(m.graph.get_state(a).values["messages"]) == 4
    assert len(m.graph.get_state(b).values["messages"]) == 2


@pytest.mark.parametrize("answer,expected", [("yes", "Done"), ("no", "declined")])
def test_human_in_the_loop(answer, expected):
    m = load("06_human_in_the_loop")
    cfg = {"configurable": {"thread_id": f"hitl-{answer}"}}
    out = m.graph.invoke({"ticket": "please refund me"}, cfg)
    assert "__interrupt__" in out
    assert m.graph.get_state(cfg).next == ("manager_approval",)
    out = m.graph.invoke(Command(resume=answer), cfg)
    assert expected in out["reply"]


def test_full_bot_runs_offline(monkeypatch):
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    m = load("07_full_ticket_bot")
    out = m.run("refund", "no")
    assert out["reply"] == "Refund declined."
    assert m.run("bug")["log"][-1] == "sent"
