# 先自己写完再看
"""CLI：python main.py   —— classify 用真实 LLM；interrupt 后从 stdin 读用户回答。"""
import uuid

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from common.llm import get_chat_model
from intent_router import INTENTS, build_graph


def llm_classifier_factory():
    model = get_chat_model(temperature=0)

    def classify(text: str) -> str:
        resp = model.invoke(
            f"把用户意图分类成 order/faq/complaint/unknown 之一，只回复该词。\n用户：{text}")
        tag = resp.content.strip().lower()
        return tag if tag in INTENTS else "unknown"
    return classify


def main():
    graph = build_graph(llm_classifier_factory())
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    user_input = input("您: ")
    result = graph.invoke({"messages": [HumanMessage(content=user_input)],
                           "clarify_count": 0}, config=cfg)
    while "__interrupt__" in result:
        print("Agent 反问:", result["__interrupt__"][0].value["question"])
        answer = input("您: ")
        result = graph.invoke(Command(resume=answer), config=cfg)
    print("Agent:", result["messages"][-1].content)


if __name__ == "__main__":
    main()
