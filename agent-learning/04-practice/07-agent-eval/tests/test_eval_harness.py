"""07-agent-eval 测试：grader 逻辑、聚合数学、报告——脚本化假 agent。"""
import json
import tempfile
from pathlib import Path

import pytest

from eval_harness import (LLMJudge, TrialResult, aggregate, evaluate_agent,
                          extract_transcript, outcome_grader, pass_at_k,
                          render_report, run_trial, tool_sequence_grader)


def _trial(task_id, *passed):
    from eval_harness import GradeResult
    return TrialResult(task_id, [GradeResult(f"g{i}", p) for i, p in enumerate(passed)], steps=2)


def test_outcome_grader():
    task = {"expected_outcome": {"contains": ["42", "answer"]}}
    assert outcome_grader(task, {"answer": "the answer is 42"}).passed
    assert not outcome_grader(task, {"answer": "the answer is 7"}).passed


def test_tool_sequence_grader_order():
    task = {"expected_tools": ["read_file", "write_file"]}
    good = [{"role": "tool", "name": "read_file"}, {"role": "tool", "name": "write_file"}]
    bad = [{"role": "tool", "name": "write_file"}, {"role": "tool", "name": "read_file"}]
    assert tool_sequence_grader(task, good).passed
    assert not tool_sequence_grader(task, bad).passed


def test_extract_transcript():
    msgs = [{"role": "user"}, {"role": "assistant"},
            {"role": "tool", "name": "read_file", "content": "x"},
            {"role": "assistant"}]
    assert [m["name"] for m in extract_transcript(msgs)] == ["read_file"]


def test_llm_judge_wraps_callable():
    j = LLMJudge(lambda t, tr, o: (True, "fine"))
    r = j.judge({}, [], {})
    assert r.passed and r.name == "llm_judge"


def test_pass_at_k():
    trials = [_trial("a", True), _trial("a", False),
              _trial("b", False), _trial("b", False)]
    # a 两 trial 一过一败 → 至少一次过；b 全败 → pass@2 = 0.5
    assert pass_at_k(trials, 2) == pytest.approx(0.5)


def test_aggregate_math():
    trials = [_trial("a", True), _trial("a", False), _trial("b", True)]
    agg = aggregate(trials)
    assert agg["n_tasks"] == 2 and agg["n_trials"] == 3
    assert agg["pass_rate"] == pytest.approx((0.5 + 1.0) / 2)
    assert agg["avg_steps"] == pytest.approx(2.0)


def test_run_trial_and_report(tmp_path):
    def fake_agent(task_input):
        return {"answer": "file A content", "steps": 2, "stopped_by": "final",
                "messages": [{"role": "tool", "name": "read_file", "content": "file A content"}]}
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text(json.dumps(
        {"id": "t1", "input": "x", "expected_outcome": {"contains": ["file A"]},
         "expected_tools": ["read_file"]}) + "\n", encoding="utf-8")
    out = evaluate_agent(fake_agent, tasks, n_trials=3)
    assert out["aggregate"]["pass_rate"] == 1.0
    assert "Eval Report" in out["report"] and "| t1 |" in out["report"]
