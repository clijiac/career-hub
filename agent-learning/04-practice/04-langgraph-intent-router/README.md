# 04 · LangGraph 意图路由

> 对应讲义：[../../02-notes/10-langgraph.md](../../02-notes/10-langgraph.md) §2.13（照那个走查实现）
> **规则：先自己写，别看 `solution/`。**

## 目标

手写 LangGraph 图：classify → 条件路由（order/faq/complaint/unknown）→ clarify 经 `interrupt()` 等用户新输入 → `clarify_count` 超上限转人工 → aggregate。检查点记忆按 thread_id 隔离。

## 验收标准

- [ ] 三条意图路由各走各的子流程
- [ ] unknown → `__interrupt__`；`Command(resume=...)` 注入新消息回 classify 重新分类
- [ ] `clarify_count` ≥ 2 → `handoff_human`（不无限反问）
- [ ] 不同 thread_id 互不干扰
- [ ] 测试全过

## 关键设计点（面试会追问）

- clarify 必须 `interrupt()` + append 新 HumanMessage——只画回边不注入新输入会死循环。
- classifier 可注入：测试用规则、生产用 LLM。
