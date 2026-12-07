"""05-rag-finance-qa · starter 评估模块（讲义 16）。"""
from __future__ import annotations

import json
from pathlib import Path

from rag_lib import Chunk, RagPipeline


def load_golden(path: str | Path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def recall_at_k(retrieved: list[Chunk], relevant_docs: list[str], k: int) -> float:
    """TODO(1): top-k 命中的相关 doc 占 relevant_docs 的比例（空 → 0.0）。"""
    raise NotImplementedError("TODO(1)")


def hit_rate(retrieved: list[Chunk], relevant_docs: list[str], k: int) -> float:
    """TODO(2): recall_at_k>0 → 1.0 否则 0.0。"""
    raise NotImplementedError("TODO(2)")


def mrr(retrieved: list[Chunk], relevant_docs: list[str], k: int) -> float:
    """TODO(3): 第一个命中相关 doc 的 rank 倒数；无命中 → 0.0。"""
    raise NotImplementedError("TODO(3)")


def token_coverage(retrieved: list[Chunk], key_tokens: list[str], k: int) -> float:
    """TODO(4): key_tokens 出现在 top-k 文本中的比例（无 key_tokens → 1.0）。"""
    raise NotImplementedError("TODO(4)")


def evaluate(pipe: RagPipeline, golden: list[dict], mode: str,
             k: int = 5, refuse_threshold: float | None = None) -> dict:
    """TODO(5): 对可答样本算 recall/mrr/hit/coverage 均值；给了阈值时算拒答准确率。
    返回 {"mode":..., "recall@k":..., "mrr":..., "hit_rate":..., "token_cov":...[, "refusal_acc":...]}"""
    raise NotImplementedError("TODO(5)")


def compare(modes=("dense", "bm25", "hybrid"), data_dir=None, golden_path=None):
    """TODO(6): 跑三种 mode 的 evaluate 并打印对比表。"""
    raise NotImplementedError("TODO(6)")
