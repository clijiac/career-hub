# 先自己写完再看
"""02-mcp-server · 纯标准库 MCP server（stdio，JSON-RPC 2.0 换行分隔）。

协议按 03-materials/repos/mcp-spec/docs/specification/2025-11-25：
- stdin/stdout 双向 JSON-RPC；每条消息一行 JSON；日志一律走 stderr
- initialize → 能力协商；notifications/initialized → 不回包
- tools/list、tools/call（执行错误→isError:true；未知工具→-32602）
- resources/list、resources/read；ping；未知方法→-32601
"""
from __future__ import annotations

import json
import sys

PROTOCOL_VERSION = "2025-11-25"
SERVER_INFO = {"name": "practice-mcp-stdlib", "version": "0.1.0"}


def log(msg: str) -> None:
    print(f"[mcp-stdlib] {msg}", file=sys.stderr, flush=True)


def _result(msg_id, result):
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id, code, message, data=None):
    err = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": msg_id, "error": err}


# ---------- 工具与资源 ----------

def tool_echo(text: str) -> str:
    return text


def tool_add(a: float, b: float) -> str:
    return str(a + b)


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
TOOL_IMPL = {"echo": tool_echo, "add": tool_add}

RESOURCES = [
    {"uri": "memo://welcome", "name": "welcome memo",
     "mimeType": "text/plain", "description": "A tiny welcome note."},
]
RESOURCE_CONTENT = {"memo://welcome": "Welcome to your hand-written MCP server."}


def _tool_error_result(text: str):
    return {"content": [{"type": "text", "text": text}], "isError": True}


def _call_tool(name: str, arguments: dict | None):
    """执行错误 → isError result；未知工具 → 返回 None 交给调用方发 -32602。"""
    fn = TOOL_IMPL.get(name)
    if fn is None:
        return None
    args = arguments or {}
    try:
        if name == "echo":
            if not isinstance(args.get("text"), str):
                return _tool_error_result("argument 'text' must be a string")
            return {"content": [{"type": "text", "text": fn(args["text"])}], "isError": False}
        if name == "add":
            a, b = args.get("a"), args.get("b")
            if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
                return _tool_error_result("arguments 'a' and 'b' must be numbers")
            return {"content": [{"type": "text", "text": fn(a, b)}], "isError": False}
    except Exception as e:  # 业务异常 → 执行错误
        return _tool_error_result(f"tool failed: {e}")
    return _tool_error_result(f"unhandled tool {name}")


def handle_message(msg: dict):
    """处理一条 JSON-RPC 消息；返回要回写的 dict 或 None（通知无响应）。"""
    method = msg.get("method", "")
    msg_id = msg.get("id")
    is_notification = "id" not in msg

    if method == "notifications/initialized" or method.startswith("notifications/"):
        return None
    if is_notification:
        return None

    if method == "initialize":
        params = msg.get("params") or {}
        client_ver = params.get("protocolVersion")
        # 能力协商：支持就用客户端版本，否则回自己的
        negotiated = client_ver if client_ver == PROTOCOL_VERSION else PROTOCOL_VERSION
        return _result(msg_id, {
            "protocolVersion": negotiated,
            "capabilities": {"tools": {"listChanged": False},
                             "resources": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        })
    if method == "ping":
        return _result(msg_id, {})
    if method == "tools/list":
        return _result(msg_id, {"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name", "")
        res = _call_tool(name, params.get("arguments"))
        if res is None:
            return _error(msg_id, -32602, f"Unknown tool: {name}")
        return _result(msg_id, res)
    if method == "resources/list":
        return _result(msg_id, {"resources": RESOURCES})
    if method == "resources/read":
        params = msg.get("params") or {}
        uri = params.get("uri", "")
        if uri not in RESOURCE_CONTENT:
            return _error(msg_id, -32602, f"Unknown resource: {uri}")
        return _result(msg_id, {"contents": [
            {"uri": uri, "mimeType": "text/plain", "text": RESOURCE_CONTENT[uri]}]})

    return _error(msg_id, -32601, f"Method not found: {method}")


def main() -> None:
    log("server started (stdio)")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            resp = _error(None, -32700, "Parse error")
        else:
            resp = handle_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    log("stdin closed, exiting")


if __name__ == "__main__":
    main()
