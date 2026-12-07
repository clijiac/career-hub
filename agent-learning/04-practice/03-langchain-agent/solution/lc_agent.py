# 先自己写完再看
"""03-langchain-agent：LangChain v1 API 最小 agent（讲义 09）。

覆盖：create_agent / @tool / StructuredTool+Pydantic args_schema /
SummarizationMiddleware(trigger=..., keep=...) / @before_model 自定义裁剪 /
checkpointer + thread_id 记忆 / BaseCallbackHandler 工具日志。
"""
from __future__ import annotations

from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware, before_model
from langchain.messages import RemoveMessage
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import HumanMessage, trim_messages
from langchain_core.tools import StructuredTool, tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.message import REMOVE_ALL_MESSAGES
from pydantic import BaseModel, Field


# ---------- 工具 ----------

@tool
def get_weather(city: str) -> str:
    """Get the current weather of a city (practice stub)."""
    return f"{city}: sunny, 26°C"


class CalcArgs(BaseModel):
    expression: str = Field(description="Arithmetic expression, e.g. '(1+2)*3'")


def _calc(expression: str) -> str:
    # 拒绝 **（9**9**9 指数爆炸会挂起）与超长输入
    if "**" in expression or len(expression) > 64:
        return "ERROR: expression too complex"
    if not all(c in "0123456789+-*/(). %eE" for c in expression):
        return "ERROR: disallowed characters"
    try:
        return str(eval(expression, {"__builtins__": {}}, {}))
    except Exception as e:
        return f"ERROR: {e}"


calculator = StructuredTool.from_function(
    _calc, name="calculator",
    description="Evaluate a basic arithmetic expression.",
    args_schema=CalcArgs,
)


# ---------- middleware：消息裁剪 ----------

@before_model
def trim_before_model(state, runtime):
    """模型调用前把持久化历史裁到最近 6 条（保留 system）。

    注意：add_messages reducer 下"返回子集"并不会删除——
    必须 RemoveMessage(id=REMOVE_ALL_MESSAGES) 先删干净、再把要留的追加回去
    （langchain-docs short-term-memory.mdx 的官方写法）。
    start_on="human" 保证带 tool_calls 的 AIMessage 不会和它的 ToolMessage 被切开。
    """
    messages = state["messages"]
    trimmed = trim_messages(
        messages, strategy="last", max_tokens=6,
        token_counter=len, include_system=True,
        start_on="human", allow_partial=False)
    if len(trimmed) == len(messages):
        return None  # 无需更新
    return {"messages": [RemoveMessage(id=REMOVE_ALL_MESSAGES), *trimmed]}


# ---------- callback：工具调用日志 ----------

class ToolLogger(BaseCallbackHandler):
    def __init__(self):
        self.events: list[tuple[str, str]] = []

    def on_tool_start(self, serialized, input_str, **kwargs):
        name = (serialized or {}).get("name", "?")
        self.events.append(("start", name))

    def on_tool_end(self, output, **kwargs):
        self.events.append(("end", str(output)[:80]))


def build_agent(model, checkpointer=None, extra_middleware=None):
    """装配 agent：模型可注入（测试用 ScriptedToolCallingModel，生产用 ChatOpenAI）。"""
    middleware = [
        SummarizationMiddleware(
            model=model, trigger=("tokens", 200), keep=("messages", 4)),
        trim_before_model,
    ]
    if extra_middleware:
        middleware += list(extra_middleware)
    return create_agent(
        model=model,
        tools=[get_weather, calculator],
        middleware=middleware,
        checkpointer=checkpointer or InMemorySaver(),
    )


def ask(agent, text: str, thread_id: str, callbacks=None):
    """同一 thread_id 续聊；不同 thread_id 隔离。"""
    config = {"configurable": {"thread_id": thread_id}}
    if callbacks:
        config["callbacks"] = callbacks
    result = agent.invoke({"messages": [HumanMessage(content=text)]}, config=config)
    return result["messages"][-1].content
