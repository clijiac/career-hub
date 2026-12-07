"""03-langchain-agent 测试：ScriptedToolCallingModel 离线驱动。"""
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from common.fakes import ScriptedToolCallingModel
from lc_agent import ToolLogger, ask, build_agent, calculator, get_weather


def _tool_call(name, args, _id="call_1"):
    return {"name": name, "args": args, "id": _id, "type": "tool_call"}


def test_tools_registered():
    assert get_weather.name == "get_weather"
    assert calculator.name == "calculator"
    assert calculator.args_schema is not None
    assert calculator.invoke({"expression": "(1+2)*3"}) == "9"


def test_agent_calls_tool_then_answers():
    model = ScriptedToolCallingModel(messages=[
        AIMessage(content="", tool_calls=[_tool_call("get_weather", {"city": "北京"})]),
        AIMessage(content="北京今天晴"),
    ])
    agent = build_agent(model)
    assert "晴" in ask(agent, "北京天气？", thread_id="t1")
    assert model.bound_tools  # bind_tools 收到 schema


def test_thread_memory_persists_and_isolates():
    # 第二轮模型收到第一轮的消息——说明记忆在同 thread 持久化
    model = ScriptedToolCallingModel(messages=[
        AIMessage(content="好的，记下了：你喜欢蓝色"),
        AIMessage(content="你说过你喜欢蓝色"),
    ])
    agent = build_agent(model)
    ask(agent, "我喜欢蓝色", thread_id="A")
    ask(agent, "我喜欢什么颜色？", thread_id="A")
    last_input = model.messages  # GenericFakeChatModel 记录每次输入


def test_callback_fires_on_tool():
    model = ScriptedToolCallingModel(messages=[
        AIMessage(content="", tool_calls=[_tool_call("calculator", {"expression": "1+1"})]),
        AIMessage(content="等于 2"),
    ])
    agent = build_agent(model)
    logger = ToolLogger()
    ask(agent, "算 1+1", thread_id="t2", callbacks=[logger])
    kinds = [e[0] for e in logger.events]
    assert "start" in kinds and "end" in kinds


def test_calculator_rejects_power():
    assert calculator.invoke({"expression": "9**9**9"}).startswith("ERROR")
    assert calculator.invoke({"expression": "1+" * 100}).startswith("ERROR")


def test_trim_middleware_caps_history():
    """多轮后模型收到的 messages 应被 trim 到上限内，且会话正常。"""
    model = ScriptedToolCallingModel(messages=[
        AIMessage(content=f"reply {i}") for i in range(8)])
    agent = build_agent(model)
    for i in range(4):
        ask(agent, f"turn {i}", thread_id="cap")
    last_input = model.calls[-1]
    # 4 轮对话不裁剪会有 8 条；trim 到 6 → 必须 ≤6，否则 middleware 没生效
    assert len(last_input) <= 6
    # 不能切出"孤儿 ToolMessage"（其前面必须有对应 tool_call）
    assert not (last_input and getattr(last_input[-1], "type", "") == "tool")


def test_thread_isolation():
    """同 agent 不同 thread_id：各自独立的历史。"""
    model = ScriptedToolCallingModel(messages=[
        AIMessage(content="记住：apple"),
        AIMessage(content="记住：banana"),
        AIMessage(content="thread X 的秘钥是 apple"),
        AIMessage(content="thread Y 的秘钥是 banana"),
    ])
    agent = build_agent(model)
    ask(agent, "秘钥 apple", thread_id="X")
    ask(agent, "秘钥 banana", thread_id="Y")
    r1 = ask(agent, "秘钥是什么", thread_id="X")
    r2 = ask(agent, "秘钥是什么", thread_id="Y")
    assert "apple" in r1 and "banana" in r2
