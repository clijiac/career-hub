# 先自己写完再看
"""07-agent-eval：Agent 评估 harness（讲义 19）。

对 01 的 nano agent 跑 tasks.jsonl：每 task N trials → 三类 grader 打分 →
聚合 pass rate / pass@k / 平均步数 → 输出 Markdown 报告。

task schema: {"id", "input", "expected_outcome": {"contains": [...]},
              "expected_tools": ["read_file", ...]}
"""
from __future__ import annotations

import json
import statistics
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol


# ---------- grader ----------

@dataclass
class GradeResult:
    name: str
    passed: bool
    detail: str = ""


def outcome_grader(task: dict, outcome: dict) -> GradeResult:
    """code-based：检查最终答案文本是否包含期望子串。"""
    answer = outcome.get("answer", "")
    expects = task.get("expected_outcome", {}).get("contains", [])
    missing = [e for e in expects if e not in answer]
    return GradeResult("outcome", not missing,
                       "" if not missing else f"missing: {missing}")


def tool_sequence_grader(task: dict, transcript: list[dict]) -> GradeResult:
    """code-based：transcript 中调用的工具序列 ⊇ 期望序列（保持顺序）。"""
    called = [m["name"] for m in transcript if m.get("role") == "tool"]
    expected = task.get("expected_tools", [])
    it = iter(called)
    ok = all(t in it for t in expected) if expected else True
    return GradeResult("tool_sequence", ok,
                       "" if ok else f"called={called} expected⊆{expected}")


class JudgeProtocol(Protocol):
    def judge(self, task: dict, transcript: list[dict], outcome: dict) -> GradeResult: ...


class LLMJudge:
    """model-based grader：接口包装一个 callable(task, transcript, outcome) -> (passed, detail)。
    生产：包 LLM 调用；测试：包脚本桩。"""
    def __init__(self, fn: Callable):
        self.fn = fn

    def judge(self, task, transcript, outcome) -> GradeResult:
        passed, detail = self.fn(task, transcript, outcome)
        return GradeResult("llm_judge", bool(passed), detail or "")


# ---------- transcript 提取 ----------

def extract_transcript(messages: list[dict]) -> list[dict]:
    """从 agent messages 里抽出工具调用记录 [{role:tool, name, content}]。"""
    return [m for m in messages if m.get("role") == "tool"]


# ---------- harness ----------

@dataclass
class TrialResult:
    task_id: str
    grades: list[GradeResult] = field(default_factory=list)
    steps: int = 0
    stopped_by: str = ""

    @property
    def passed(self) -> bool:
        return all(g.passed for g in self.grades)


def run_trial(run_agent_fn, task: dict, graders: list) -> TrialResult:
    """run_agent_fn(task_input) -> {"answer","messages","steps","stopped_by"}"""
    outcome = run_agent_fn(task["input"])
    transcript = extract_transcript(outcome["messages"])
    grades = []
    for g in graders:
        if isinstance(g, str):
            if g == "outcome":
                grades.append(outcome_grader(task, outcome))
            elif g == "tool_sequence":
                grades.append(tool_sequence_grader(task, transcript))
        else:  # LLMJudge 类
            grades.append(g.judge(task, transcript, outcome))
    return TrialResult(task["id"], grades,
                       outcome.get("steps", 0), outcome.get("stopped_by", ""))


def pass_at_k(trials: list[TrialResult], k: int) -> float:
    """pass@k：每个 task 至少一次通过的比例（k ≤ trials per task）。"""
    by_task: dict[str, list[bool]] = {}
    for t in trials:
        by_task.setdefault(t.task_id, []).append(t.passed)
    if not by_task:
        return 0.0
    ok = sum(1 for rs in by_task.values() if any(rs[:k]))
    return ok / len(by_task)


def aggregate(trials: list[TrialResult]) -> dict:
    by_task: dict[str, list[TrialResult]] = {}
    for t in trials:
        by_task.setdefault(t.task_id, []).append(t)
    pass_rates = {tid: sum(t.passed for t in ts) / len(ts)
                  for tid, ts in by_task.items()}
    steps = [t.steps for t in trials]
    return {
        "n_tasks": len(by_task),
        "n_trials": len(trials),
        "pass_rate": sum(pass_rates.values()) / len(pass_rates) if pass_rates else 0.0,
        "per_task": pass_rates,
        "pass@1": pass_at_k(trials, 1),
        "avg_steps": statistics.mean(steps) if steps else 0.0,
    }


def render_report(agg: dict, trials: list[TrialResult]) -> str:
    lines = ["# Agent Eval Report",
             f"- tasks: {agg['n_tasks']} | trials: {agg['n_trials']}",
             f"- pass_rate: {agg['pass_rate']:.2f} | pass@1: {agg['pass@1']:.2f} "
             f"| avg_steps: {agg['avg_steps']:.1f}", "",
             "| task | pass_rate |", "| --- | --- |"]
    for tid, r in agg["per_task"].items():
        lines.append(f"| {tid} | {r:.2f} |")
    fails = [t for t in trials if not t.passed]
    if fails:
        lines += ["", "## Failed trials"]
        for t in fails:
            bad = [f"{g.name}({g.detail})" for g in t.grades if not g.passed]
            lines.append(f"- {t.task_id}: {'; '.join(bad)}")
    return "\n".join(lines)


def evaluate_agent(run_agent_fn, tasks_path, n_trials: int = 2,
                   graders=("outcome", "tool_sequence"), judge=None):
    """主入口：读 tasks.jsonl → 每 task n_trials → 打分 → 聚合 → 报告。"""
    tasks = [json.loads(l) for l in Path(tasks_path).read_text(encoding="utf-8").splitlines()
             if l.strip()]
    gr = list(graders) + ([judge] if judge else [])
    trials = [run_trial(run_agent_fn, t, gr)
              for t in tasks for _ in range(n_trials)]
    agg = aggregate(trials)
    return {"aggregate": agg, "trials": trials,
            "report": render_report(agg, trials)}
