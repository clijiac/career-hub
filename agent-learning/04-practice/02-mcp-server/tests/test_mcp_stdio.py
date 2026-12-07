"""02-mcp-server 测试：subprocess 起真实 stdio server，走完整握手与每个方法。"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SERVER = HERE.parent / os.environ.get("PRACTICE_IMPL", "starter") / "mcp_stdio_server.py"


class StdioClient:
    def __init__(self, server_path):
        self.proc = subprocess.Popen(
            [sys.executable, str(server_path)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8")

    def request(self, method, params=None, _id=1):
        msg = {"jsonrpc": "2.0", "id": _id, "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)
        return json.loads(self.proc.stdout.readline())

    def notify(self, method, params=None):
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

    def _send(self, msg):
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()


@pytest.fixture()
def server():
    c = StdioClient(SERVER)
    yield c
    c.close()


def test_initialize_capabilities(server):
    r = server.request("initialize", {
        "protocolVersion": "2025-11-25",
        "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}})
    assert "result" in r
    assert r["result"]["protocolVersion"] == "2025-11-25"
    assert "tools" in r["result"]["capabilities"]
    assert r["result"]["serverInfo"]["name"]


def test_full_handshake_then_ping(server):
    server.request("initialize", {"protocolVersion": "2025-11-25",
                                  "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
    server.notify("notifications/initialized")   # 不应有回包
    r = server.request("ping")
    assert r.get("result") == {}


def test_tools_list(server):
    r = server.request("tools/list")
    names = {t["name"] for t in r["result"]["tools"]}
    assert {"echo", "add"} <= names
    for t in r["result"]["tools"]:
        assert t["inputSchema"]["type"] == "object"


def test_tools_call_success(server):
    r = server.request("tools/call", {"name": "add", "arguments": {"a": 2, "b": 3}})
    assert r["result"]["isError"] is False
    assert r["result"]["content"][0]["text"] == "5"


def test_tools_call_execution_error_is_isError(server):
    """参数类型错 → 执行错误（isError:true 的 result，不是 protocol error）。"""
    r = server.request("tools/call", {"name": "add", "arguments": {"a": "x", "b": 3}})
    assert "result" in r
    assert r["result"]["isError"] is True
    assert "a" in r["result"]["content"][0]["text"] or "number" in r["result"]["content"][0]["text"]


def test_unknown_tool_is_protocol_error(server):
    r = server.request("tools/call", {"name": "nope", "arguments": {}})
    assert "error" in r
    assert r["error"]["code"] == -32602


def test_resources_list_and_read(server):
    r = server.request("resources/list")
    uris = {x["uri"] for x in r["result"]["resources"]}
    assert "memo://welcome" in uris
    r2 = server.request("resources/read", {"uri": "memo://welcome"})
    contents = r2["result"]["contents"]
    assert contents[0]["uri"] == "memo://welcome"
    assert "Welcome" in contents[0]["text"]


def test_unknown_resource_error(server):
    r = server.request("resources/read", {"uri": "memo://nope"})
    assert r["error"]["code"] == -32602


def test_unknown_method(server):
    r = server.request("bogus/method")
    assert r["error"]["code"] == -32601


def test_sdk_server_if_available():
    """SDK 版对照：能用 SDK 的 stdio client 连得上。"""
    sdk = HERE.parent / "solution_sdk" / "mcp_sdk_server.py"
    if not sdk.exists():
        pytest.skip("no sdk server")
    try:
        import anyio
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError:
        pytest.skip("mcp sdk not installed")

    # 子进程要把 .pydeps（及 pywin32 子目录）放上 PYTHONPATH
    pydeps = Path(__file__).resolve().parents[3] / ".pydeps"
    env = dict(os.environ)
    extra = os.pathsep.join(
        str(p) for p in [pydeps, pydeps / "win32", pydeps / "win32" / "lib"] if p.is_dir())
    env["PYTHONPATH"] = extra + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")

    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(sdk)], env=env)
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tools = await s.list_tools()
                assert {t.name for t in tools.tools} >= {"echo", "add"}
                res = await s.call_tool("add", {"a": 1, "b": 2})
                assert "3" in res.content[0].text
    anyio.run(go)
