# 02 · 手写 MCP Server（stdio）

> 对应讲义：[../../02-notes/06-mcp.md](../../02-notes/06-mcp.md) ｜ 协议基准：`../../03-materials/repos/mcp-spec/docs/specification/2025-11-25/`
> **规则：先自己写，别看 `solution/`。**

## 目标

用**纯标准库**实现一个 stdio MCP server：换行分隔 JSON-RPC 2.0、日志走 stderr、完整生命周期与错误语义。

## 验收标准

- [ ] `initialize` 返回 protocolVersion + capabilities + serverInfo；`notifications/initialized` 不回包
- [ ] `ping` → `{}`；`tools/list` 两个工具；`tools/call` 正确路由
- [ ] 执行错误 → result + `isError:true`；未知工具/资源 → error `-32602`；未知方法 → `-32601`；JSON 解析失败 → `-32700`
- [ ] `resources/list` + `resources/read` 正常
- [ ] 全部测试通过

## 用真客户端验证（可选）

```bash
# MCP Inspector
npx @modelcontextprotocol/inspector python solution/mcp_stdio_server.py
```
Claude Desktop 配置片段（`claude_desktop_config.json`）：
```json
{"mcpServers": {"practice": {"command": "python",
  "args": ["<绝对路径>/04-practice/02-mcp-server/solution/mcp_stdio_server.py"]}}}
```

## SDK 对照版

`solution_sdk/mcp_sdk_server.py` 用官方 SDK 复刻同一服务（**mcp 2.x 是 `MCPServer`，1.x 叫 `FastMCP`**）——对照看你手写版多写了哪些协议细节。
