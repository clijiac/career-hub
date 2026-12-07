# 08 · FastAPI Agent 服务

> 对应讲义：[../../02-notes/22-fastapi.md](../../02-notes/22-fastapi.md)
> **规则：先自己写，别看 `solution/`。**

## 目标

把 agent 包成生产形 HTTP 服务：JSON 接口 + SSE 流式 + 依赖注入可替换 + 中间件 + lifespan + 异常处理。

## 验收标准

- [ ] `POST /chat` → `ChatOut{reply, session_id}`
- [ ] `POST /chat/stream` → SSE（`data: ...` 行 + `data: [done]`）
- [ ] `Depends(get_agent)` 注入；测试用 `dependency_overrides` 换假 agent
- [ ] 中间件：透传/生成 `X-Request-Id` + `X-Process-Time-Ms` 头
- [ ] lifespan 设 `app.state.ready`；`/healthz` 报 ready
- [ ] `AgentError` → `{"error":{"type","message"}}` 且状态码 502
- [ ] 测试全过

## 接真 agent

`solution/main.py` 演示把 03 的 LangChain agent 适配成 `AgentLike` 并用 `dependency_overrides` 接线；`uvicorn service:app`。
