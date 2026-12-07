"""离线 fake：不联网即可跑全部测试。

- FakeOpenAIClient：模拟 openai 客户端 chat.completions.create，按脚本返回响应；
  每次调用记录收到的 messages/tools，便于测试断言。
- ScriptedToolCallingModel：LangChain chat model，按脚本返回预先构造好的
  AIMessage（可含 tool_calls）；bind_tools 记录 schema 后返回自身。
"""
from __future__ import annotations

import json
import types
from typing import Any, Iterator

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage


def make_response(content: str | None = None,
                  tool_calls: list[dict] | None = None,
                  finish_reason: str = "stop"):
    """构造一个 OpenAI 风格的 chat completion 响应对象。

    tool_calls 元素: {"id": "call_1", "name": "read_file", "arguments": {"path": "a"}}
    arguments 会被 json.dumps 成字符串，与真实 API 一致。
    """
    tc = None
    if tool_calls:
        tc = [
            types.SimpleNamespace(
                id=t.get("id", f"call_{i}"),
                type="function",
                function=types.SimpleNamespace(
                    name=t["name"],
                    arguments=t["arguments"] if isinstance(t["arguments"], str)
                              else json.dumps(t["arguments"], ensure_ascii=False),
                ),
            )
            for i, t in enumerate(tool_calls)
        ]
    message = types.SimpleNamespace(role="assistant", content=content, tool_calls=tc)
    choice = types.SimpleNamespace(index=0, message=message, finish_reason=finish_reason)
    return types.SimpleNamespace(
        id="chatcmpl-fake", object="chat.completion", choices=[choice],
        usage=types.SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    )


class _Completions:
    def __init__(self, parent: "FakeOpenAIClient"):
        self._parent = parent

    def create(self, *, model, messages, tools=None, **kw):
        return self._parent._create(model=model, messages=messages, tools=tools, **kw)


class _Chat:
    def __init__(self, parent):
        self.completions = _Completions(parent)


class FakeOpenAIClient:
    """脚本化 OpenAI 客户端。

    responses: list —— 每次 create() 弹出队首响应（make_response(...) 的返回值）。
    calls: list[dict] —— 记录每次 create() 收到的参数，测试可断言。
    """
    def __init__(self, responses: list):
        self._responses = list(responses)
        self.calls: list[dict] = []
        self.chat = _Chat(self)

    def _create(self, *, model, messages, tools=None, **kw):
        self.calls.append({"model": model, "messages": list(messages), "tools": tools, **kw})
        if not self._responses:
            raise AssertionError("FakeOpenAIClient: 脚本用尽，agent 多调了一次 LLM")
        return self._responses.pop(0)


class ScriptedToolCallingModel(GenericFakeChatModel):
    """按脚本返回 AIMessage 的 LangChain 假模型；支持 bind_tools（记录 schema）。

    messages: list[BaseMessage] —— 依次返回（GenericFakeChatModel 行为）。
    bound_tools: 记录 bind_tools 传入的工具 schema，测试可断言。
    """
    bound_tools: list = []
    calls: list = []

    def __init__(self, messages=None, **kwargs):
        # GenericFakeChatModel 要求 Iterator；接受 list 更友好
        if isinstance(messages, list):
            messages = iter(messages)
        super().__init__(messages=messages, **kwargs)
        self.calls = []

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.calls.append(list(messages))   # 记录每次模型收到的完整输入
        return super()._generate(messages, stop=stop,
                                 run_manager=run_manager, **kwargs)

    def bind_tools(self, tools, **kwargs):
        self.bound_tools = list(tools)
        return self
