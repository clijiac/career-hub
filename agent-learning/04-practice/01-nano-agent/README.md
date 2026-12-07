# 01 · Nano Agent（手写最小 Agent 循环）

> 对应讲义：[../../02-notes/04-nano-agent.md](../../02-notes/04-nano-agent.md)
> **规则：先自己写，别看 `solution/`** —— 原帖核心要求"全程手写、禁止 AI 生成"。

## 目标

手写一个 OpenAI function-calling 的 agent while 循环：messages → LLM(tools schema) → tool_calls → 执行 → tool 消息带 tool_call_id → 循环 → 无 tool_calls 返回。

## 验收标准

- [ ] `run_agent` 处理单个和多个 tool_calls，tool 消息与 tool_call_id 正确配对
- [ ] 未知工具 / bad JSON / 参数错 / 执行异常都回传 `ERROR:` 的 tool 消息，不崩溃
- [ ] `max_steps` 能截停无限循环
- [ ] 文件工具沙箱在 workdir 内（`../` 逃逸被拦）
- [ ] `python -m pytest`（本练习目录上级）全过

## 提示

- assistant 消息回传时要保留 `tool_calls` 的 id/name/arguments，否则下一轮 API 报错。
- `json.loads(tc.function.arguments)` 会抛 `JSONDecodeError`——捕获它并回传错误。
- 沙箱：`Path.resolve()` 后判断 target == root 或 root 在 target.parents。

## 进阶挑战

- 给 `run_agent` 加 `on_event` 回调（讲义 04 "框架帮你吃掉了什么"——自己做一遍 tracing）。
- 用 `main.py` 接真实 LLM 跑一遍（配好 `.env`）。

## 测试

```bash
cd ../04-practice           # 或仓库根下的 04-practice
pytest 01-nano-agent        # 默认测 starter
PRACTICE_IMPL=solution pytest 01-nano-agent   # 测参考答案
```
