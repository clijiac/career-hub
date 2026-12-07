# 先自己写完再看
"""CLI：用 .env 里的真实 LLM 跑一次 nano agent。用法：
    python main.py "列出当前目录文件并总结"
"""
import sys
import tempfile
from pathlib import Path

from common.llm import get_model_name, get_openai_client
from nano_agent import run_agent


def main() -> None:
    task = " ".join(sys.argv[1:]) or "List the files in the workdir and read the first one."
    workdir = Path(tempfile.mkdtemp(prefix="nano-agent-"))
    (workdir / "hello.txt").write_text("hello agent world", encoding="utf-8")
    result = run_agent(get_openai_client(), workdir, task, model=get_model_name())
    print("stopped_by:", result["stopped_by"], "| steps:", result["steps"])
    print(result["answer"])


if __name__ == "__main__":
    main()
