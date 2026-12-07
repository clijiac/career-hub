"""06-multi-agent · starter（讲义 18）：手写 supervisor 多 Agent。

supervisor 用 Command(goto=...) 分派 worker；worker 回 supervisor；
reviewer 可打回；max_rounds 兜底。填 # TODO。
"""
from __future__ import annotations

from typing import Annotated, Callable, TypedDict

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
    review: str
    rounds: int
    final: str


def build_graph(decider: Callable[[State], str],
                researcher_fn=None, writer_fn=None, reviewer_fn=None,
                max_rounds: int = MAX_ROUNDS):
    """TODO(1):

    supervisor(state) -> Command：
      nxt = decider(state)；nxt=="finish" 或 rounds>max_rounds
        → Command(goto="finalize", update={"final": state["draft"]})
      否则 → Command(goto=nxt)
    researcher/writer/reviewer：调对应 fn(state)（未给时用默认桩），
      写回 research/draft/review，并 rounds+1
    finalize：把 final 包成 assistant message
    边：START→supervisor；三个 worker → supervisor；finalize→END
    """
    raise NotImplementedError("TODO(1): build supervisor graph")


def llm_decider(model) -> Callable[[State], str]:
    """TODO(2): 返回 decide(state)——调 model 让它输出 researcher/writer/reviewer/finish。"""
    raise NotImplementedError("TODO(2)")
