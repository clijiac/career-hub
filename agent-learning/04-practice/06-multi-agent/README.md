# 06 · 多 Agent：手写 Supervisor

> 对应讲义：[../../02-notes/18-multi-agent.md](../../02-notes/18-multi-agent.md)
> **规则：先自己写，别看 `solution/`。**

## 目标

不用现成框架抽象，手写 LangGraph supervisor：`Command(goto=...)` 分派、共享 state、reviewer 打回、`max_rounds` 防死循环。

## 验收标准

- [ ] supervisor 用 `Command(goto=nxt|"finalize")` 分派，worker 完成后回 supervisor
- [ ] 三个 worker（researcher/writer/reviewer）可注入 fn，写回共享 state
- [ ] reviewer 打回能让 writer 返工（decider 决定）
- [ ] `rounds > max_rounds` 强制 `finalize`
- [ ] 测试全过

## 提示

- 共享 state vs 消息传递：本练习是共享 state——worker 写 `research/draft/review` 字段互相可见。
- `decider` 可注入是测试关键；`llm_decider` 是生产版（讲义 18 "静态 vs 动态分工"）。
