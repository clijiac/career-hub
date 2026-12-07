# 先自己写完再看
"""05-rag-finance-qa 评估：golden set + 指标 + dense/bm25/hybrid 对比表。

指标：Recall@k、MRR、hit rate、exact-token 覆盖率（讲义 16 定义：答案关键
token 被检索结果覆盖的比例）、拒答准确率。
"""
from __future__ import annotations

import json
from pathlib import Path

from rag_lib import Chunk, RagPipeline, build_prompt


def load_golden(path: str | Path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def recall_at_k(retrieved: list[Chunk], relevant_docs: list[str], k: int) -> float:
    if not relevant_docs:
        return 0.0
    hit_docs = {c.doc_id for c in retrieved[:k]}
    return len(hit_docs & set(relevant_docs)) / len(relevant_docs)


def hit_rate(retrieved: list[Chunk], relevant_docs: list[str], k: int) -> float:
    return 1.0 if recall_at_k(retrieved, relevant_docs, k) > 0 else 0.0


def mrr(retrieved: list[Chunk], relevant_docs: list[str], k: int) -> float:
    rel = set(relevant_docs)
    for i, c in enumerate(retrieved[:k], start=1):
        if c.doc_id in rel:
            return 1.0 / i
    return 0.0


def token_coverage(retrieved: list[Chunk], key_tokens: list[str], k: int) -> float:
    """exact-token 覆盖率：key_tokens 中出现在 top-k 文本里的比例。"""
    if not key_tokens:
        return 1.0
    blob = "\n".join(c.text for c in retrieved[:k])
    hit = sum(1 for t in key_tokens if t in blob)
    return hit / len(key_tokens)


def refusal_correct(answerable: bool, refused: bool) -> bool:
    """answerable=False 时应拒答；True 时不应拒答。"""
    return refused == (not answerable)


def evaluate(pipe: RagPipeline, golden: list[dict], mode: str,
             k: int = 5, refuse_threshold: float | None = None) -> dict:
    """只评可答样本的检索指标 + 全部样本的拒答准确率（threshold 判定）。"""
    import numpy as np
    recs, mrrs, hits, covs, ref_ok = [], [], [], [], []
    for g in golden:
        res = pipe.retrieve(g["question"], mode=mode, top_k=k)
        chunks = [c for c, _ in res]
        if g["answerable"]:
            recs.append(recall_at_k(chunks, g["relevant_docs"], k))
            mrrs.append(mrr(chunks, g["relevant_docs"], k))
            hits.append(hit_rate(chunks, g["relevant_docs"], k))
            covs.append(token_coverage(chunks, g["key_tokens"], k))
        if refuse_threshold is not None:
            refused = (not res) or res[0][1] < refuse_threshold
            ref_ok.append(refusal_correct(g["answerable"], refused))
    out = {"mode": mode,
           "recall@k": float(np.mean(recs)) if recs else 0.0,
           "mrr": float(np.mean(mrrs)) if mrrs else 0.0,
           "hit_rate": float(np.mean(hits)) if hits else 0.0,
           "token_cov": float(np.mean(covs)) if covs else 0.0}
    if ref_ok:
        out["refusal_acc"] = float(np.mean(ref_ok))
    return out


def compare(modes=("dense", "bm25", "hybrid"), data_dir=None, golden_path=None):
    from rag_lib import HashTfidfEmbedder, RagPipeline, chunk_by_heading, load_corpus
    data_dir = data_dir or Path(__file__).resolve().parent.parent / "data"
    golden_path = golden_path or Path(data_dir) / "golden.jsonl"
    corpus = load_corpus(data_dir)
    chunks = [c for doc, text in corpus for c in chunk_by_heading(text, doc)]
    pipe = RagPipeline(chunks, embedder=HashTfidfEmbedder())
    golden = load_golden(golden_path)
    rows = [evaluate(pipe, golden, m) for m in modes]
    header = f"{'mode':<8} {'recall@5':>9} {'mrr':>6} {'hit':>6} {'tok_cov':>8}"
    lines = [header, "-" * len(header)]
    for r in rows:
        lines.append(f"{r['mode']:<8} {r['recall@k']:>9.2f} {r['mrr']:>6.2f} "
                     f"{r['hit_rate']:>6.2f} {r['token_cov']:>8.2f}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(compare())
