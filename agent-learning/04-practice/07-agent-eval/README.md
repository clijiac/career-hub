# 07 · Agent 评估 Harness

> 对应讲义：[../../02-notes/19-evaluation.md](../../02-notes/19-evaluation.md)（task/trial/grader/outcome 术语对照）
> **规则：先自己写，别看 `solution/`。**

## 目标

对 01 的 nano agent 建一套评估 harness：tasks.jsonl → N trials → 三类 grader → 聚合 → Markdown 报告。

## 验收标准

- [ ] `outcome_grader`（答案含期望子串）、`tool_sequence_grader`（调用序列按序匹配）
- [ ] `LLMJudge` 接口包装（生产 LLM / 测试桩）
- [ ] `pass@k`、`aggregate`（pass_rate/avg_steps）、`render_report`
- [ ] `evaluate_agent` 一键跑完出报告
- [ ] 测试全过

## 提示

- transcript = messages 里 `role=="tool"` 的记录——评"过程"用 transcript、评"结果"用 outcome（讲义 19 的分层）。
