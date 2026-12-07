# 先自己写完再看
"""CLI：python main.py —— 对真实 LLM 驱动的 nano agent 跑 eval。"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "01-nano-agent" / "solution"))
from common.llm import get_model_name, get_openai_client
from nano_agent import run_agent

from eval_harness import evaluate_agent


def main():
    workdir = Path(tempfile.mkdtemp(prefix="eval-"))
    (workdir / "a.txt").write_text("file A content", encoding="utf-8")
    client = get_openai_client()

    def run(task_input):
        return run_agent(client, workdir, task_input, model=get_model_name())

    out = evaluate_agent(run, Path(__file__).parent / "tasks.jsonl", n_trials=2)
    print(out["report"])


if __name__ == "__main__":
    main()
