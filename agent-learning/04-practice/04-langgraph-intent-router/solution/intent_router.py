# 先自己写完再看
"""04-langgraph-intent-router：讲义 10 §2.13 的意图路由系统。

classify → 条件路由(order/faq/complaint/unknown→clarify|human) → aggregate。
clarify 用 interrupt() 等用户新输入（注入 HumanMessage 回 classify）；
clarify_count 上限 → handoff_human 转人工。classifier 可注入。
"""
from __future__ import annotations

from typing import Annotated, Callable, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt

MAX_CLARIFY = 2
INTENTS = ("order", "faq", "complaint", "unknown")


class State(TypedDict):
    messages: Annotated[list, add_messages]
    intent: str
    result: str
    clarify_count: int


def _last_user_text(state: State) -> str:
    # add_messages 会把 dict 归一化成 BaseMessage 对象——只能看 .type/.content，
    # 对对象调 .get() 会 AttributeError
    for m in reversed(state["messages"]):
        if getattr(m, "type", None) == "human":
            return m.content or ""
        if isinstance(m, dict) and m.get("role") == "user":
            return m.get("content", "")
    return ""


def build_graph(classifier: Callable[[str], str],
                checkpointer=None,
                max_clarify: int = MAX_CLARIFY):
    """classifier(text) -> intent；测试注入规则版、生产注入 LLM 版。"""

    def classify_intent(state: State) -> dict:
        intent = classifier(_last_user_text(state))
        intent = intent if intent in INTENTS else "unknown"
        # 成功识别后重置澄清计数——否则本线程之后再遇 unknown 会直接转人工
        update = {"intent": intent}
        if intent != "unknown":
            update["clarify_count"] = 0
        return update

    def route(state: State) -> str:
        if state["intent"] == "unknown" and state.get("clarify_count", 0) >= max_clarify:
            return "human"
        return state["intent"]

    def order_flow(state: State) -> dict:
        return {"result": f"[order] 已为您查询订单：{_last_user_text(state)[:30]}"}

    def faq_flow(state: State) -> dict:
        return {"result": f"[faq] 已为您检索知识库：{_last_user_text(state)[:30]}"}

    def complaint_flow(state: State) -> dict:
        return {"result": f"[complaint] 已升级并创建工单：{_last_user_text(state)[:30]}"}

    def clarify(state: State) -> dict:
        answer = interrupt({"question": "请问您想查询订单、咨询问题，还是投诉？"})
        return {
            "messages": [{"role": "user", "content": str(answer)}],
            "clarify_count": state.get("clarify_count", 0) + 1,
        }

    def handoff_human(state: State) -> dict:
        return {"result": "已为您转接人工客服，请稍候。"}

    def aggregate(state: State) -> dict:
        return {"messages": [{"role": "assistant", "content": state.get("result", "")}]}

    builder = StateGraph(State)
    builder.add_node("classify", classify_intent)
    builder.add_node("order", order_flow)
    builder.add_node("faq", faq_flow)
    builder.add_node("complaint", complaint_flow)
    builder.add_node("clarify", clarify)
    builder.add_node("handoff_human", handoff_human)
    builder.add_node("aggregate", aggregate)
    builder.add_edge(START, "classify")
    builder.add_conditional_edges("classify", route, {
        "order": "order", "faq": "faq", "complaint": "complaint",
        "unknown": "clarify", "human": "handoff_human"})
    builder.add_edge("clarify", "classify")
    for n in ("order", "faq", "complaint", "handoff_human"):
        builder.add_edge(n, "aggregate")
    builder.add_edge("aggregate", END)
    return builder.compile(checkpointer=checkpointer or InMemorySaver())


def rule_based_classifier(text: str) -> str:
    """简单关键词分类器——测试和 demo 用。"""
    t = text.lower()
    if any(k in t for k in ("订单", "order", "物流", "发货")):
        return "order"
    if any(k in t for k in ("怎么", "如何", "faq", "what", "how")):
        return "faq"
    if any(k in t for k in ("投诉", "complain", "退款", "差评")):
        return "complaint"
    return "unknown"
