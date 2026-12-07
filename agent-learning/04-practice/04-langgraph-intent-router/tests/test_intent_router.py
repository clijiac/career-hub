"""04-langgraph-intent-router 测试：规则分类器离线驱动。"""
import pytest
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from intent_router import build_graph, rule_based_classifier


def _cfg(tid="t1"):
    return {"configurable": {"thread_id": tid}}


def _run(graph, text, cfg):
    return graph.invoke(
        {"messages": [HumanMessage(content=text)], "clarify_count": 0}, config=cfg)


def test_rule_classifier():
    assert rule_based_classifier("我的订单到哪了") == "order"
    assert rule_based_classifier("怎么退货？") == "faq"
    assert rule_based_classifier("我要投诉你们") == "complaint"
    assert rule_based_classifier("嗯哼") == "unknown"


@pytest.mark.parametrize("text,intent", [
    ("订单什么时候发货", "order"), ("怎么退款", "faq"), ("我要投诉", "complaint")])
def test_each_route(text, intent):
    g = build_graph(rule_based_classifier)
    r = _run(g, text, _cfg())
    assert f"[{intent}]" in r["result"]
    assert r["messages"][-1].content == r["result"]


def test_unknown_interrupt_then_resume():
    g = build_graph(rule_based_classifier)
    r = _run(g, "asdfgh", _cfg())
    assert "__interrupt__" in r                      # 图暂停等用户
    r2 = g.invoke(Command(resume="我的订单呢"), config=_cfg())
    assert "[order]" in r2["result"]


def test_clarify_count_cap_handoff():
    g = build_graph(rule_based_classifier)
    r = _run(g, "???", _cfg())
    assert "__interrupt__" in r
    r = g.invoke(Command(resume="??"), config=_cfg())     # clarify_count → 1，仍 unknown → 再 interrupt
    assert "__interrupt__" in r
    r = g.invoke(Command(resume="??"), config=_cfg())     # clarify_count → 2 → 转人工
    assert "人工" in r["result"]


def test_clarify_count_resets_after_success():
    """unknown→clarify→order 成功后，同线程再来 unknown 应再次 clarify（而非直接转人工）。"""
    g = build_graph(rule_based_classifier)
    r = _run(g, "???", _cfg())
    assert "__interrupt__" in r
    r = g.invoke(Command(resume="我的订单"), config=_cfg())   # 成功→order，clarify_count 归零
    assert "[order]" in r["result"]
    r = g.invoke({"messages": [HumanMessage(content="???")]}, config=_cfg())
    assert "__interrupt__" in r            # 再次走澄清而非转人工


def test_state_persists_per_thread():
    g = build_graph(rule_based_classifier)
    r = _run(g, "???", _cfg("A"))
    assert "__interrupt__" in r
    # 另一线程不受影响
    r2 = _run(g, "订单呢", _cfg("B"))
    assert "[order]" in r2["result"]
