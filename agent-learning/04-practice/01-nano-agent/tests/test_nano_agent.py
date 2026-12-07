"""01-nano-agent 测试：全程离线，用 FakeOpenAIClient 脚本化 LLM。"""
import json
import sys
from pathlib import Path

import pytest

from common.fakes import FakeOpenAIClient, make_response
from nano_agent import make_tools, run_agent


@pytest.fixture()
def workdir(tmp_path):
    (tmp_path / "a.txt").write_text("file A content", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("file B", encoding="utf-8")
    return tmp_path


def test_single_tool_call_then_answer(workdir):
    client = FakeOpenAIClient([
        make_response(tool_calls=[{"id": "c1", "name": "read_file",
                                   "arguments": {"path": "a.txt"}}]),
        make_response(content="A 的内容是 file A content"),
    ])
    r = run_agent(client, workdir, "读 a.txt")
    assert r["stopped_by"] == "final"
    assert "file A content" in r["answer"]
    # 第二个请求里应能看到 tool 消息回传了结果
    second_call_msgs = client.calls[1]["messages"]
    tool_msgs = [m for m in second_call_msgs if m.get("role") == "tool"]
    assert tool_msgs and "file A content" in tool_msgs[0]["content"]


def test_multiple_tool_calls_paired_by_id(workdir):
    client = FakeOpenAIClient([
        make_response(tool_calls=[
            {"id": "call_x", "name": "read_file", "arguments": {"path": "a.txt"}},
            {"id": "call_y", "name": "list_dir", "arguments": {"path": "."}},
        ]),
        make_response(content="done"),
    ])
    r = run_agent(client, workdir, "读 a 并列目录")
    msgs = client.calls[1]["messages"]
    tool_msgs = {m["tool_call_id"]: m for m in msgs if m.get("role") == "tool"}
    assert set(tool_msgs) == {"call_x", "call_y"}
    assert "file A content" in tool_msgs["call_x"]["content"]
    assert "a.txt" in tool_msgs["call_y"]["content"]


def test_bad_json_arguments_fed_back(workdir):
    client = FakeOpenAIClient([
        make_response(tool_calls=[{"id": "c1", "name": "read_file",
                                   "arguments": "{not valid json"}]),
        make_response(content="sorry, 参数错了"),
    ])
    r = run_agent(client, workdir, "x")
    tool_msgs = [m for m in client.calls[1]["messages"] if m.get("role") == "tool"]
    assert tool_msgs[0]["content"].startswith("ERROR")


def test_unknown_tool_fed_back(workdir):
    client = FakeOpenAIClient([
        make_response(tool_calls=[{"id": "c1", "name": "hack", "arguments": "{}"}]),
        make_response(content="ok"),
    ])
    run_agent(client, workdir, "x")
    tool_msgs = [m for m in client.calls[1]["messages"] if m.get("role") == "tool"]
    assert "unknown" in tool_msgs[0]["content"].lower() or "ERROR" in tool_msgs[0]["content"]


def test_max_steps(workdir):
    # 永远要求调工具 → 必须被 max_steps 截断
    client = FakeOpenAIClient([
        make_response(tool_calls=[{"id": f"c{i}", "name": "list_dir",
                                   "arguments": {"path": "."}}])
        for i in range(20)
    ])
    r = run_agent(client, workdir, "loop", max_steps=3)
    assert r["stopped_by"] == "max_steps"
    assert r["steps"] == 3


def test_path_escape_blocked(workdir):
    schemas, dispatch = make_tools(workdir)
    out = dispatch["read_file"]("../escape.txt")
    assert out.startswith("ERROR") or "escape" in out.lower()
    # 写在沙箱外也要拦
    out2 = dispatch["write_file"]("../evil.txt", "x")
    assert out2.startswith("ERROR") or "escape" in out2.lower()
    assert not (workdir.parent / "evil.txt").exists()


def test_calculator(workdir):
    _, dispatch = make_tools(workdir)
    assert dispatch["calculator"]("(1+2)*3") == "9"
    assert dispatch["calculator"]("import os").startswith("ERROR")
    assert dispatch["calculator"]("9**9**9").startswith("ERROR")   # 指数爆炸拒绝
    assert dispatch["calculator"]("1+" * 100).startswith("ERROR")  # 超长拒绝
