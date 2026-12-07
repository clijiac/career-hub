# 先自己写完再看
"""同一服务的官方 SDK 版本——对照手写版看 SDK 吃掉了多少样板。

注意：mcp Python SDK 2.x 把 FastMCP 改名为 MCPServer
（`from mcp.server.mcpserver import MCPServer`；1.x 是 FastMCP）。
运行：python mcp_sdk_server.py
"""
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("practice-mcp-sdk")


@mcp.tool()
def echo(text: str) -> str:
    """Echo back the input text."""
    return text


@mcp.tool()
def add(a: float, b: float) -> str:
    """Add two numbers and return the sum as text."""
    return str(a + b)


@mcp.resource("memo://welcome")
def welcome() -> str:
    """A tiny welcome note."""
    return "Welcome to your hand-written MCP server."


if __name__ == "__main__":
    mcp.run("stdio")
