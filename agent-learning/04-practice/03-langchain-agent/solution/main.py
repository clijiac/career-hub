# 先自己写完再看
"""CLI：真实模型跑一遍。python main.py"""
from common.llm import get_chat_model
from lc_agent import ToolLogger, ask, build_agent


def main():
    agent = build_agent(get_chat_model())
    logger = ToolLogger()
    print(ask(agent, "北京天气怎么样？", thread_id="demo", callbacks=[logger]))
    print(ask(agent, "刚才那个城市再算个 3*7？", thread_id="demo"))
    print("tool events:", logger.events)


if __name__ == "__main__":
    main()
