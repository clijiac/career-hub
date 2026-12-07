# 先自己写完再看
"""CLI：python main.py"""
from common.llm import get_chat_model
from supervisor import build_graph, llm_decider


def main():
    g = build_graph(llm_decider(get_chat_model(temperature=0)))
    r = g.invoke({"task": "写一段 RAG 简介", "messages": [], "rounds": 0})
    print(r["final"])


if __name__ == "__main__":
    main()
