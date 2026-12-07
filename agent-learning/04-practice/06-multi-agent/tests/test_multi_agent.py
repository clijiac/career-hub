"""06-multi-agent 测试：可注入 decider/worker 桩，离线。"""
import pytest

from supervisor import build_graph


def scripted_decider(*seq):
    it = iter(seq)
    return lambda state: next(it, "finish")


def test_routing_order():
    """decider 脚本依次走 researcher→writer→reviewer→finish。"""
    calls = []
    g = build_graph(
        scripted_decider("researcher", "writer", "reviewer", "finish"),
        researcher_fn=lambda s: calls.append("researcher") or "R",
        writer_fn=lambda s: calls.append("writer") or "D",
        reviewer_fn=lambda s: calls.append("reviewer") or "APPROVED")
    r = g.invoke({"task": "t", "messages": [], "rounds": 0})
    assert calls == ["researcher", "writer", "reviewer"]
    assert r["final"] == "D"


def test_review_sends_back():
    """reviewer 返工：decider 让 writer 重写一轮。"""
    drafts = iter(["v1", "v2"])
    g = build_graph(
        scripted_decider("researcher", "writer", "reviewer", "writer", "reviewer", "finish"),
        researcher_fn=lambda s: "R",
        writer_fn=lambda s: next(drafts),
        reviewer_fn=lambda s: "APPROVED")
    r = g.invoke({"task": "t", "messages": [], "rounds": 0})
    assert r["final"] == "v2"


def test_max_rounds_guard():
    """decider 永远要干活 → max_rounds 截停到 finalize。"""
    g = build_graph(scripted_decider(*["researcher"] * 20),
                    researcher_fn=lambda s: "R", max_rounds=2)
    r = g.invoke({"task": "t", "messages": [], "rounds": 0})
    assert "final" in r        # 到 finalize 而不是死循环


def test_shared_state():
    """worker 写 state，后续 worker 能看到——共享 state 通信。"""
    seen = {}
    g = build_graph(
        scripted_decider("researcher", "writer", "finish"),
        researcher_fn=lambda s: "RESEARCH-DATA",
        writer_fn=lambda s: seen.setdefault("research", s.get("research")) or "D")
    r = g.invoke({"task": "t", "messages": [], "rounds": 0})
    assert seen["research"] == "RESEARCH-DATA"
