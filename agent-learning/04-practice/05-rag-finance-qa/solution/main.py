# 先自己写完再看
"""CLI：python main.py "你的问题"  —— 检索 + 生成（有 LLM key 时真生成，否则打印 prompt）。"""
import sys
from pathlib import Path

from rag_lib import HashTfidfEmbedder, RagPipeline, build_prompt, chunk_by_heading, load_corpus


def main():
    query = " ".join(sys.argv[1:]) or "基金的投资范围是什么？"
    data_dir = Path(__file__).resolve().parent.parent / "data"
    chunks = [c for d, t in load_corpus(data_dir) for c in chunk_by_heading(t, d)]
    pipe = RagPipeline(chunks, embedder=HashTfidfEmbedder())
    results = pipe.retrieve(query, mode="hybrid", top_k=5)
    print("== retrieved ==")
    for c, s in results:
        print(f"  {s:.3f}  {c.id}  {c.text[:40]}...")
    prompt = build_prompt(query, results)
    try:
        from common.llm import get_chat_model
        ans = get_chat_model().invoke(prompt).content
        print("\n== answer ==\n", ans)
    except Exception as e:
        print("\n(no LLM configured, printing prompt)\n", prompt[:800])


if __name__ == "__main__":
    main()
