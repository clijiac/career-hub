"""02-mcp-server · starter：纯标准库 MCP server（stdio, JSON-RPC 2.0）。

协议按 03-materials/repos/mcp-spec/docs/specification/2025-11-25 ——
先读那份 spec 再写。骨架都给了，填 # TODO。
"""
from __future__ import annotations

import json
import sys

PROTOCOL_VERSION = "2025-11-25"
SERVER_INFO = {"name": "practice-mcp-stdlib", "version": "0.1.0"}


def log(msg: str) -> None:
    """日志只能走 stderr——stdout 被协议消息占用。"""
    print(f"[mcp-stdlib] {msg}", file=sys.stderr, flush=True)


def _result(msg_id, result):  # TODO(1): 返回 {"jsonrpc":"2.0","id":...,"result":...}
    raise NotImplementedError


def _error(msg_id, code, message, data=None):  # TODO(2): JSON-RPC error 对象
    raise NotImplementedError


TOOLS = [
    {"name": "echo", "description": "Echo back the input text.",
     "inputSchema": {"type": "object",
                     "properties": {"text": {"type": "string"}},
                     "required": ["text"]}},
    {"name": "add", "description": "Add two numbers and return the sum as text.",
     "inputSchema": {"type": "object",
                     "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
                     "required": ["a", "b"]}},
]
RESOURCES = [{"uri": "memo://welcome", "name": "welcome memo",
              "mimeType": "text/plain", "description": "A tiny welcome note."}]


def _call_tool(name: str, arguments: dict | None):
    """TODO(3): 执行 echo/add。

    - 未知工具：返回 None（让 handle_message 发协议错误 -32602）
    - 参数类型错 / 业务异常：返回 {"content":[{"type":"text","text":...}],"isError":True}
    - 成功：{"content":[{"type":"text","text":...}],"isError":False}
    """
    raise NotImplementedError


def handle_message(msg: dict):
    """TODO(4): 路由 method 并返回响应 dict（通知返回 None）。

    - "initialize"            → result: protocolVersion/capabilities/serverInfo
    - "notifications/*"       → 无 id 的通知一律不响应
    - "ping"                  → result: {}
    - "tools/list"            → result: {"tools": TOOLS}
    - "tools/call"            → _call_tool；None → error(-32602, "Unknown tool: X")
    - "resources/list"        → result: {"resources": RESOURCES}
    - "resources/read"        → 未知 uri → -32602；成功 → {"contents":[{uri,mimeType,text}]}
    - 其他                    → error(-32601, "Method not found: X")
    """
    raise NotImplementedError


def main() -> None:
    """TODO(5): 逐行读 stdin → json.loads → handle_message →
    有响应就 json.dumps 一行写 stdout 并 flush。JSON 解析失败 → error(-32700)。
    写完运行：python mcp_stdio_server.py  （Ctrl+D 结束 stdin 退出）
    """
    raise NotImplementedError


if __name__ == "__main__":
    main()
