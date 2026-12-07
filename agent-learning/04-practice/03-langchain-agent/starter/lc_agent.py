"""03-langchain-agent · starter（讲义 09）。

用 LangChain v1 API 装配一个 agent。签名都在，填 # TODO。
允许 import：langchain.agents / langchain.agents.middleware /
langchain_core.tools / langchain_core.callbacks / langgraph.checkpoint.memory / pydantic
"""
from __future__ import annotations

from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware, before_model
from langchain_core.callbacks import BaseCallbackHandler
from langchain.messages import RemoveMessage
from langchain_core.messages import HumanMessage, trim_messages
from langgraph.graph.message import REMOVE_ALL_MESSAGES
from langchain_core.tools import StructuredTool, tool
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field


# TODO(1): @tool 装饰的 get_weather(city: str) -> str（返回假数据即可，描述写清楚）
@tool
def get_weather(city: str) -> str:
    """Get the current weather of a city (practice stub)."""
    raise NotImplementedError("TODO(1)")

class CalcArgs(BaseModel):
    expression: str = Field(description="Arithmetic expression, e.g. '(1+2)*3'")


def _calc(expression: str) -> str:
    # 安全要求：拒绝 "**"（9**9**9 会指数爆炸挂起）和超长输入（如 >64 字符），
    # 失败返回 "ERROR: ..." 字符串
    raise NotImplementedError("TODO(2)")

# TODO(2): 用 StructuredTool.from_function + args_schema=CalcArgs 造 calculator 工具
#          （函数体可对算式做安全校验，失败返回 "ERROR: ..."）
calculator = StructuredTool.from_function(
    _calc, name="calculator",
    description="Evaluate a basic arithmetic expression.",
    args_schema=CalcArgs)


# TODO(3): @before_model 的 trim_before_model(state, runtime)
#          目标：持久化历史裁到最近 6 条（保留 system）。
#          关键：add_messages reducer 下"返回更少 messages"不会删除——
#          必须先 RemoveMessage(id=REMOVE_ALL_MESSAGES)（from langgraph.graph.message），
#          再把要留的消息追加进去：
#            return {"messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES), *trimmed]}
#          用 trim_messages(strategy="last", token_counter=len, include_system=True,
#                          start_on="human") —— start_on="human" 防止带 tool_calls 的
#          AIMessage 和它的 ToolMessage 被切开。
#          无需裁剪时返回 None。


class ToolLogger(BaseCallbackHandler):
    """TODO(4): on_tool_start / on_tool_end 把事件 append 到 self.events。"""

    def __init__(self):
        self.events: list[tuple[str, str]] = []

    def on_tool_start(self, serialized, input_str, **kwargs):
        raise NotImplementedError("TODO(4)")

    def on_tool_end(self, output, **kwargs):
        raise NotImplementedError("TODO(4)")


def build_agent(model, checkpointer=None, extra_middleware=None):
    """TODO(5): create_agent 装配——

    - tools=[get_weather, calculator]
    - middleware=[SummarizationMiddleware(model=model, trigger=("tokens", 200), keep=("messages", 4)), trim_before_model]
    - checkpointer=InMemorySaver()（未传入时）
    """
    raise NotImplementedError("TODO(5): assemble the agent")


def ask(agent, text: str, thread_id: str, callbacks=None):
    """TODO(6): agent.invoke + config 里传 thread_id（以及可选 callbacks），返回最后一条 AI 消息文本。"""
    raise NotImplementedError("TODO(6): invoke with thread_id")
