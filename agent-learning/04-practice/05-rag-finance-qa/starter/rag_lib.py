"""05-rag-finance-qa · starter（讲义 14-16）。签名都在，填 # TODO。"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Chunk:
    id: str
    doc_id: str
    text: str
    meta: dict = field(default_factory=dict)


def load_corpus(data_dir: str | Path) -> list[tuple[str, str]]:
    """TODO(1): 返回 [(文件名, 文本)]，遍历 data_dir 下所有 .md 文件。"""
    raise NotImplementedError("TODO(1)")


def chunk_fixed(text: str, doc_id: str, size: int = 200, overlap: int = 40) -> list[Chunk]:
    """TODO(2): 固定长度+重叠切分；chunk id 形如 f"{doc_id}#f{n}"。"""
    raise NotImplementedError("TODO(2)")


def chunk_by_heading(text: str, doc_id: str) -> list[Chunk]:
    """TODO(3): 按 Markdown 标题（#{1,3} 开头）切分；每块保留其标题行。
    chunk id 形如 f"{doc_id}#h{i}"；meta 里存 {"section": 标题文本}。"""
    raise NotImplementedError("TODO(3)")


class HashTfidfEmbedder:
    """离线确定性 embedder（已提供，不用改）。中文用字 bigram+词；hashing-tfidf。"""
    def __init__(self, dim: int = 512):
        self.dim = dim
        self._idf: Counter = Counter()
        self._n_docs = 0

    @staticmethod
    def tokens(text: str) -> list[str]:
        words = re.findall(r"[A-Za-z0-9_.%]+|[一-鿿]", text.lower())
        bigrams = [a + b for a, b in zip(words, words[1:])
                   if re.fullmatch(r"[一-鿿]+", a + b)]
        return words + bigrams

    def fit(self, texts: list[str]) -> None:
        self._n_docs = len(texts)
        self._idf = Counter()
        for t in texts:
            for tok in set(self.tokens(t)):
                self._idf[tok] += 1

    def embed(self, text: str):
        import numpy as np
        tf = Counter(self.tokens(text))
        v = np.zeros(self.dim)
        for tok, c in tf.items():
            h = int(hashlib.md5(tok.encode()).hexdigest(), 16) % self.dim
            df = max(self._idf.get(tok, 0), 1)
            idf = math.log((self._n_docs + 1) / df) + 1.0
            v[h] += c * idf
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    def embed_query(self, text: str):
        return self.embed(text)


class OpenAIEmbedder:
    """真实 embedding（OpenAI-compatible endpoint），需要 .env 配置。"""
    def __init__(self, client, model: str):
        self.client, self.model = client, model

    def embed(self, text: str):
        import numpy as np
        r = self.client.embeddings.create(model=self.model, input=text)
        v = np.array(r.data[0].embedding)
        return v / np.linalg.norm(v)

    def embed_query(self, text: str):
        return self.embed(text)


class VectorIndex:
    """TODO(4): build() 对 chunks 调 embedder.fit + embed 存矩阵；
    search() 用余弦相似（向量已归一化→点积即可）返回 top_k [(chunk,score)]。"""
    def __init__(self, embedder):
        self.embedder = embedder
        self.chunks: list[Chunk] = []
        self._mat = None

    def build(self, chunks: list[Chunk]) -> None:
        raise NotImplementedError("TODO(4)")

    def search(self, query: str, top_k: int = 10) -> list[tuple[Chunk, float]]:
        raise NotImplementedError("TODO(4)")


class BM25:
    """TODO(5): 手写 BM25。
    build(): 分词、doc_len、avgdl、df
    score(): Σ idf(t)·f(t)·(k1+1) / (f(t)+k1·(1-b+b·dl/avgdl))
    idf(): 用 Lucene 形式 ln(1 + (N-df+0.5)/(df+0.5))——恒正，原式在 df>N/2 时变负
    search(): 全量打分排序取 top_k
    """
    def __init__(self, k1: float = 1.5, b: float = 0.75, tokenizer=None):
        self.k1, self.b = k1, b
        self.tokenizer = tokenizer or HashTfidfEmbedder.tokens

    def build(self, chunks: list[Chunk]) -> None:
        raise NotImplementedError("TODO(5)")

    def search(self, query: str, top_k: int = 10) -> list[tuple[Chunk, float]]:
        raise NotImplementedError("TODO(5)")


def rrf_fuse(rankings: list[list[tuple[Chunk, float]]], k: int = 60,
             top_k: int = 10) -> list[tuple[Chunk, float]]:
    """TODO(6): score = Σ 1/(k+rank)，按 chunk.id 合并，返回 top_k。"""
    raise NotImplementedError("TODO(6)")


class Reranker:
    """重排接口；默认直通。"""
    def rerank(self, query: str, results: list[tuple[Chunk, float]]) -> list[tuple[Chunk, float]]:
        return results


class RagPipeline:
    """TODO(7): __init__ 建 vindex+bm25；retrieve(mode) 支持 dense/bm25/hybrid。"""
    def __init__(self, chunks, embedder=None, reranker=None):
        raise NotImplementedError("TODO(7)")

    def retrieve(self, query: str, mode: str = "hybrid", top_k: int = 10):
        raise NotImplementedError("TODO(7)")


def build_prompt(query: str, results: list[tuple[Chunk, float]],
                 min_score: float | None = None) -> str:
    """TODO(8): 生成带【资料N】(doc_id/chunk id 标注)、引用、拒答指令的 prompt。"""
    raise NotImplementedError("TODO(8)")


def should_refuse(results: list[tuple[Chunk, float]], threshold: float) -> bool:
    """TODO(9): 无结果或最高分低于阈值 → True。"""
    raise NotImplementedError("TODO(9)")
