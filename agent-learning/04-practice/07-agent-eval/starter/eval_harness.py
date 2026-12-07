"""07-agent-eval · starter（讲义 19）：评估 harness。填 # TODO。"""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


@dataclass
class GradeResult:
    name: str
    passed: bool
    detail: str = ""


def outcome_grader(task: dict, outcome: dict) -> GradeResult:
    """TODO(1): outcome["answer"] 含 expected_outcome.contains 全部子串 → passed。"""
    raise NotImplementedError("TODO(1)")


def tool_sequence_grader(task: dict, transcript: list[dict]) -> GradeResult:
    """TODO(2): transcript（role=="tool" 的消息）中的 name 序列按顺序包含 expected_tools。"""
    raise NotImplementedError("TODO(2)")


class LLMJudge:
    """model-based grader：包一个 callable(task, transcript, outcome) -> (passed, detail)。"""
    def __init__(self, fn: Callable):
        self.fn = fn

    def judge(self, task, transcript, outcome) -> GradeResult:
        # TODO(3): 调 self.fn 并包成 GradeResult(name="llm_judge")
        raise NotImplementedError("TODO(3)")


def extract_transcript(messages: list[dict]) -> list[dict]:
    """TODO(4): 从 agent messages 抽出 role=="tool" 的消息列表。"""
    raise NotImplementedError("TODO(4)")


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
    """TODO(5): run_agent_fn(task["input"]) → outcome；
    extract_transcript；对每个 grader（"outcome"/"tool_sequence" 字符串或 LLMJudge）打分。"""
    raise NotImplementedError("TODO(5)")


def pass_at_k(trials: list[TrialResult], k: int) -> float:
    """TODO(6): 每个 task 至少一次 passed 的比例。"""
    raise NotImplementedError("TODO(6)")


def aggregate(trials: list[TrialResult]) -> dict:
    """TODO(7): {"n_tasks","n_trials","pass_rate","per_task","pass@1","avg_steps"}"""
    raise NotImplementedError("TODO(7)")


def render_report(agg: dict, trials: list[TrialResult]) -> str:
    """TODO(8): Markdown 报告：总指标 + 每 task pass_rate 表 + 失败明细。"""
    raise NotImplementedError("TODO(8)")


def evaluate_agent(run_agent_fn, tasks_path, n_trials: int = 2,
                   graders=("outcome", "tool_sequence"), judge=None):
    """TODO(9): 主入口——读 jsonl、每 task n_trials、aggregate、render_report。"""
    raise NotImplementedError("TODO(9)")
