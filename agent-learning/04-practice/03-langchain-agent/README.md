# 03 · LangChain Agent（v1 API）

> 对应讲义：[../../02-notes/09-langchain.md](../../02-notes/09-langchain.md) ｜ API 以本地 `langchain-docs` 为准（v1）。
> **规则：先自己写，别看 `solution/`。**

## 目标

用 `create_agent` 装配 agent，亲手过一遍 v1 核心 API：`@tool`、`StructuredTool.from_function` + Pydantic `args_schema`、`SummarizationMiddleware(trigger=..., keep=...)`、自定义 `@before_model` 裁剪、`InMemorySaver` + `thread_id` 记忆、`BaseCallbackHandler` 工具日志。

## 验收标准

- [ ] `calculator` 用 `args_schema=CalcArgs`（Pydantic）
- [ ] `@before_model` 用 `trim_messages` 裁到最近 6 条、保留 system、无需裁时返回 None
- [ ] `SummarizationMiddleware(model=..., trigger=("tokens", 200), keep=("messages", 4))`
- [ ] 同 thread_id 记忆连续、跨 thread 隔离
- [ ] `ToolLogger` 记录 start/end 事件
- [ ] 测试全过

## 提示

- `trim_messages(..., token_counter=len)` 把条数当"token"数用，方便教学。
- 测试里的 `ScriptedToolCallingModel` 按脚本回 AIMessage（含 tool_calls）——看它就知道 agent 每步要什么。
