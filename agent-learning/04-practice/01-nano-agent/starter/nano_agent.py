"""01-nano-agent · starter：手写最小 function-calling agent 循环。

对照讲义 04。函数签名都给你了，把 # TODO 填完；
本模块所有 NotImplementedError 处都是需要你自己实现的部分。
"""
from __future__ import annotations

import json
from pathlib import Path


def _resolve_in_workdir(workdir: str | Path, path: str) -> Path:
    """把相对路径解析到 workdir 内；越界抛 ValueError（../ 逃逸、绝对路径逃逸都要拦）。"""
    # TODO(1): 用 Path.resolve() 实现沙箱；提示：判断 target 是否等于 root 或 root 在其 parents 中
    raise NotImplementedError("TODO(1): implement sandboxed path resolution")


def make_tools(workdir: str | Path):
    """返回 (schemas, dispatch)。

    schemas: OpenAI tools 参数（JSON schema 列表），工具：
      - read_file(path)            读 workdir 内文本文件
      - write_file(path, content)  写文件（自动建父目录）
      - list_dir(path=".")         列目录
      - calculator(expression)     安全算式求值（限制字符集，失败返回 "ERROR: ..." 字符串）
    dispatch: {"name": callable}
    工具内部出错时不要抛异常——返回 "ERROR: ..." 字符串，让错误作为工具结果回传给模型。
    """
    # TODO(2): 实现四个工具 + schemas + dispatch
    # calculator 安全要求：拒绝 "**"（9**9**9 指数爆炸会挂起）和超长输入（>64 字符）
    raise NotImplementedError("TODO(2): implement tools and schemas")


def run_agent(client, workdir: str | Path, task: str,
              model: str = "fake-model", max_steps: int = 10,
              system: str | None = None) -> dict:
    """跑 agent loop，返回 {"answer", "messages", "steps", "stopped_by"}。

    循环要点：
      1. client.chat.completions.create(model=..., messages=..., tools=schemas)
      2. assistant 消息（含 tool_calls 时保留 id/name/arguments）追加进 messages
      3. 无 tool_calls → stopped_by="final" 返回；达到 max_steps → "max_steps" 返回
      4. 每个 tool_call：解析 arguments(json) → 查 dispatch → 调用 →
         任何失败（未知工具/bad JSON/参数错/执行异常）都要变成 "ERROR: ..." 的
         tool 消息回传，tool 消息必须带正确的 tool_call_id 和 name。
    """
    # TODO(3): 实现 agent loop
    raise NotImplementedError("TODO(3): implement the agent loop")
