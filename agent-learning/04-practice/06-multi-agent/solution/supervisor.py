# 先自己写完再看
"""06-multi-agent：手写 LangGraph supervisor（讲义 18）。

supervisor 节点用 Command(goto=...) 分派到 researcher/writer/reviewer worker；
共享 state；reviewer 可打回 writer 重做；max_rounds 防死循环。
"""
from __future__ import annotations

from typing import Annotated, Callable, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command

MAX_ROUNDS = 3
WORKERS = ("researcher", "writer", "reviewer")


class State(TypedDict):
    messages: Annotated[list, add_messages]
    task: str
    research: str
    draft: str
    review: str          # "APPROVED" 或反馈意见
    rounds: int
    final: str


def build_graph(decider: Callable[[State], str],
                researcher_fn=None, writer_fn=None, reviewer_fn=None,
                max_rounds: int = MAX_ROUNDS):
    """decider(state) -> "researcher"|"writer"|"reviewer"|"finish" —— supervisor 的脑。
    各 worker_fn 可注入（测试用桩，生产用 LLM 节点）。"""

    def supervisor(state: State) -> Command:
        nxt = decider(state)
        if nxt == "finish" or state.get("rounds", 0) > max_rounds:
            return Command(goto="finalize", update={"final": state.get("draft", "")})
        return Command(goto=nxt)

    def researcher(state: State) -> dict:
        fn = researcher_fn or (lambda s: f"research notes about: {s['task']}")
        return {"research": fn(state), "rounds": state.get("rounds", 0) + 1}

    def writer(state: State) -> dict:
        fn = writer_fn or (lambda s: f"draft based on: {s.get('research','')}")
        return {"draft": fn(state), "rounds": state.get("rounds", 0) + 1}

    def reviewer(state: State) -> dict:
        fn = reviewer_fn or (lambda s: "APPROVED")
        return {"review": fn(state), "rounds": state.get("rounds", 0) + 1}

    def finalize(state: State) -> dict:
        return {"messages": [{"role": "assistant", "content": state.get("final", "")}]}

    builder = StateGraph(State)
    builder.add_node("supervisor", supervisor)
    builder.add_node("researcher", researcher)
    builder.add_node("writer", writer)
    builder.add_node("reviewer", reviewer)
    builder.add_node("finalize", finalize)
    builder.add_edge(START, "supervisor")
    # 三个 worker 干完都回 supervisor 再分派
    for w in WORKERS:
        builder.add_edge(w, "supervisor")
    builder.add_edge("finalize", END)
    return builder.compile()


def llm_decider(model) -> Callable[[State], str]:
    """生产版 supervisor 决策：让 LLM 看 state 决定下一步。"""
    def decide(state: State) -> str:
        prompt = (
            "你是 supervisor。状态：task=%s research=%s draft=%s review=%s。\n"
            "决定下一步：researcher(还没调研)/writer(有调研没草稿)/"
            "reviewer(有草稿待审)/finish(review 为 APPROVED 或已完成)。只回复该词。"
            % (state["task"], bool(state.get("research")),
               bool(state.get("draft")), state.get("review", "")))
        tag = model.invoke(prompt).content.strip().lower()
        for w in (*WORKERS, "finish"):
            if tag.startswith(w):
                return w
        return "finish"
    return decide
