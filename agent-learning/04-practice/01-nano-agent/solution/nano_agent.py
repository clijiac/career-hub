# 先自己写完再看 —— 这是参考实现，不是给你抄的。
"""01-nano-agent：最小 function-calling agent 循环（讲义 04 对应）。

循环：messages → LLM(tools schema) → tool_calls → 逐个执行 → tool 消息(带 tool_call_id) → 循环
直到 LLM 不再返回 tool_calls 或达到 max_steps。
"""
from __future__ import annotations

import json
from pathlib import Path


def _resolve_in_workdir(workdir: str | Path, path: str) -> Path:
    """把用户给的相对路径解析到 workdir 内；越界（.. / 绝对路径逃逸）抛 ValueError。"""
    root = Path(workdir).resolve()
    target = (root / path).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"path escapes workdir: {path!r}")
    return target


def make_tools(workdir: str | Path):
    """返回 (schemas, dispatch)：OpenAI tools schema 列表 + name→callable 字典。"""

    def _safe_resolve(path: str):
        try:
            return _resolve_in_workdir(workdir, path), None
        except ValueError as e:
            return None, f"ERROR: {e}"

    def read_file(path: str) -> str:
        p, err = _safe_resolve(path)
        if err:
            return err
        if not p.is_file():
            return f"ERROR: no such file: {path}"
        return p.read_text(encoding="utf-8")

    def write_file(path: str, content: str) -> str:
        p, err = _safe_resolve(path)
        if err:
            return err
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"wrote {len(content)} chars to {path}"

    def list_dir(path: str = ".") -> str:
        p, err = _safe_resolve(path)
        if err:
            return err
        if not p.is_dir():
            return f"ERROR: no such dir: {path}"
        return "\n".join(sorted(x.name for x in p.iterdir()))

    def calculator(expression: str) -> str:
        # 拒绝 **（9**9**9 指数爆炸会挂起）与超长输入
        if "**" in expression or len(expression) > 64:
            return "ERROR: expression too complex"
        # 只允许安全算式字符，拒绝任意 exec
        if not all(c in "0123456789+-*/(). %eE" for c in expression):
            return "ERROR: expression contains disallowed characters"
        try:
            return str(eval(expression, {"__builtins__": {}}, {}))  # noqa: S307
        except Exception as e:  # 除零/语法错等 → 作为工具结果回传
            return f"ERROR: {e}"

    schemas = [
        {"type": "function", "function": {
            "name": "read_file",
            "description": "Read a UTF-8 text file inside the working directory.",
            "parameters": {"type": "object",
                           "properties": {"path": {"type": "string", "description": "relative path"}},
                           "required": ["path"]}}},
        {"type": "function", "function": {
            "name": "write_file",
            "description": "Write text content to a file inside the working directory.",
            "parameters": {"type": "object",
                           "properties": {"path": {"type": "string"},
                                          "content": {"type": "string"}},
                           "required": ["path", "content"]}}},
        {"type": "function", "function": {
            "name": "list_dir",
            "description": "List entries of a directory inside the working directory.",
            "parameters": {"type": "object",
                           "properties": {"path": {"type": "string", "default": "."}},
                           "required": []}}},
        {"type": "function", "function": {
            "name": "calculator",
            "description": "Evaluate a basic arithmetic expression like (1+2)*3.",
            "parameters": {"type": "object",
                           "properties": {"expression": {"type": "string"}},
                           "required": ["expression"]}}},
    ]
    dispatch = {"read_file": read_file, "write_file": write_file,
                "list_dir": list_dir, "calculator": calculator}
    return schemas, dispatch


def run_agent(client, workdir: str | Path, task: str,
              model: str = "fake-model", max_steps: int = 10,
              system: str | None = None) -> dict:
    """跑一个 agent loop。client 是 openai 风格客户端（可用 FakeOpenAIClient 替换）。

    返回 {"answer": str, "messages": list, "steps": int, "stopped_by": "final"|"max_steps"}
    """
    schemas, dispatch = make_tools(workdir)
    messages = [
        {"role": "system", "content": system or "You are a helpful agent. Use tools when needed."},
        {"role": "user", "content": task},
    ]
    steps = 0
    while True:
        resp = client.chat.completions.create(model=model, messages=messages, tools=schemas)
        msg = resp.choices[0].message
        steps += 1

        # 把 assistant 消息（含 tool_calls）按 OpenAI 线格式追加
        assistant_msg = {"role": "assistant", "content": msg.content}
        if msg.tool_calls:
            assistant_msg["tool_calls"] = [
                {"id": tc.id, "type": "function",
                 "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                for tc in msg.tool_calls
            ]
        messages.append(assistant_msg)

        if not msg.tool_calls:
            return {"answer": msg.content or "", "messages": messages,
                    "steps": steps, "stopped_by": "final"}
        if steps >= max_steps:
            return {"answer": msg.content or "", "messages": messages,
                    "steps": steps, "stopped_by": "max_steps"}

        for tc in msg.tool_calls:
            fn = dispatch.get(tc.function.name)
            if fn is None:
                result = f"ERROR: unknown tool {tc.function.name!r}"
            else:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError as e:
                    result = f"ERROR: bad JSON arguments: {e}"
                else:
                    try:
                        result = str(fn(**args))
                    except TypeError as e:
                        result = f"ERROR: bad arguments: {e}"
                    except Exception as e:
                        result = f"ERROR: tool failed: {e}"
            messages.append({"role": "tool", "tool_call_id": tc.id,
                             "name": tc.function.name, "content": result})
