# 先自己写完再看
"""生产接线：把真实 agent（如 03 的 LangChain agent）包进服务。

    uvicorn service:app --reload   （service.py 里替换 get_agent 依赖即可）
这里演示怎么把 lc_agent 适配成 AgentLike。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "03-langchain-agent" / "solution"))
from common.llm import get_chat_model
from lc_agent import ask, build_agent

import service


class LangChainAgent:
    def __init__(self):
        self._agent = build_agent(get_chat_model())
        self._tid = "svc"

    def invoke(self, text: str) -> str:
        return ask(self._agent, text, thread_id=self._tid)

    async def astream(self, text: str):
        async for chunk, _meta in self._agent.astream(
                {"messages": [{"role": "user", "content": text}]},
                {"configurable": {"thread_id": self._tid}},
                stream_mode="messages"):
            if chunk.content:
                yield chunk.content


def get_lc_agent():
    return LangChainAgent()


app = service.create_app()
app.dependency_overrides[service.get_agent] = get_lc_agent
