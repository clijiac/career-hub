"""04-langgraph-intent-router · starter（讲义 10 §2.13）。

build_graph(classifier) → 编译好的图；规则按讲义走查：
classify → 条件路由 order/faq/complaint/unknown→clarify|human → aggregate。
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
    """TODO(1): 从 messages 里取最后一条 human/user 消息的文本。
    注意：add_messages 会把消息归一化成 BaseMessage 对象——
    用 m.type == "human" / m.content，别对对象调 .get()。"""
    raise NotImplementedError("TODO(1)")


def build_graph(classifier: Callable[[str], str],
                checkpointer=None,
                max_clarify: int = MAX_CLARIFY):
    """TODO(2): 按讲义 §2.13 建图。

    节点：classify / order / faq / complaint / clarify / handoff_human / aggregate
    路由：route(state) —— intent=="unknown" 且 clarify_count>=max_clarify → "human"，否则返回 intent
    细节：分类成功（intent != "unknown"）时把 clarify_count 重置为 0，
          否则同一 thread 之后再遇 unknown 会直接转人工。
    clarify：interrupt({"question": ...}) 拿用户回答 → append HumanMessage + clarify_count+1
    handoff_human：result="已为您转接人工客服，请稍候。"
    aggregate：把 result 包成 assistant message
    编译：builder.compile(checkpointer=checkpointer or InMemorySaver())
    """
    raise NotImplementedError("TODO(2): build the intent router graph")


def rule_based_classifier(text: str) -> str:
    """TODO(3): 关键词规则分类：订单/order/物流→order；怎么/如何/faq→faq；投诉/退款→complaint；否则 unknown。"""
    raise NotImplementedError("TODO(3)")
