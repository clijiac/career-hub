# 先自己写完再看
"""05-rag-finance-qa：金融文档 RAG 管线（讲义 14-16）。

模块：loader → chunker（fixed+overlap / heading-aware）→ embedder（可插拔，
默认离线 hash-tfidf）→ VectorIndex（cosine）/ BM25（手写）→ hybrid+RRF →
rerank（接口，默认 no-op）→ 生成 prompt（引用+拒答）。
"""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path


# ---------- 数据结构与 loader ----------

@dataclass
class Chunk:
    id: str
    doc_id: str
    text: str
    meta: dict = field(default_factory=dict)


def load_corpus(data_dir: str | Path) -> list[tuple[str, str]]:
    """返回 [(doc_id, text)]，doc_id 为文件名。"""
    return [(p.name, p.read_text(encoding="utf-8"))
            for p in sorted(Path(data_dir).glob("*.md"))]


# ---------- 切分 ----------

def chunk_fixed(text: str, doc_id: str, size: int = 200, overlap: int = 40) -> list[Chunk]:
    """固定长度+重叠切分（按字符近似 token）。"""
    chunks, i, n = [], 0, 0
    while i < len(text):
        piece = text[i:i + size].strip()
        if piece:
            chunks.append(Chunk(id=f"{doc_id}#f{n}", doc_id=doc_id, text=piece,
                                meta={"chunker": "fixed"}))
        n += 1
        i += size - overlap
    return chunks


def chunk_by_heading(text: str, doc_id: str) -> list[Chunk]:
    """按 Markdown 标题层级切分：每个 ##/### 块一个 chunk，标题行并入正文。"""
    parts = re.split(r"(?m)(?=^#{1,3}\s)", text)
    chunks = []
    for i, part in enumerate(parts):
        part = part.strip()
        if not part:
            continue
        first = part.splitlines()[0].lstrip("# ").strip()
        chunks.append(Chunk(id=f"{doc_id}#h{i}", doc_id=doc_id, text=part,
                            meta={"chunker": "heading", "section": first}))
    return chunks


# ---------- Embedder（可插拔）----------

class HashTfidfEmbedder:
    """离线确定性 embedder：词 unigram+bigram 的 hashing-tfidf 向量，维度 dim。

    中文按"字 bigram + 词"切分，保证无分词器也能跑。
    """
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


# ---------- 向量索引 ----------

class VectorIndex:
    def __init__(self, embedder):
        self.embedder = embedder
        self.chunks: list[Chunk] = []
        self._mat = None

    def build(self, chunks: list[Chunk]) -> None:
        import numpy as np
        self.chunks = list(chunks)
        if hasattr(self.embedder, "fit"):
            self.embedder.fit([c.text for c in self.chunks])
        self._mat = np.array([self.embedder.embed(c.text) for c in self.chunks])

    def search(self, query: str, top_k: int = 10) -> list[tuple[Chunk, float]]:
        import numpy as np
        if self._mat is None or not len(self.chunks):
            return []
        q = self.embedder.embed_query(query)
        scores = self._mat @ q
        order = np.argsort(-scores)[:top_k]
        return [(self.chunks[i], float(scores[i])) for i in order]


# ---------- BM25（手写）----------

class BM25:
    def __init__(self, k1: float = 1.5, b: float = 0.75, tokenizer=None):
        self.k1, self.b = k1, b
        self.tokenizer = tokenizer or HashTfidfEmbedder.tokens

    def build(self, chunks: list[Chunk]) -> None:
        self.chunks = list(chunks)
        self.doc_tokens = [self.tokenizer(c.text) for c in self.chunks]
        self.dl = [len(t) for t in self.doc_tokens]
        self.avgdl = sum(self.dl) / max(len(self.dl), 1)
        df = Counter()
        for toks in self.doc_tokens:
            for t in set(toks):
                df[t] += 1
        self.df = df
        self.N = len(self.chunks)

    def _idf(self, term: str) -> float:
        # Lucene 形式：log(1 + (N-df+0.5)/(df+0.5)) —— 恒正，
        # 原始 BM25 形式在 df>N/2 时会变负数
        df = self.df.get(term, 0)
        return math.log(1 + (self.N - df + 0.5) / (df + 0.5))

    def score(self, query: str, idx: int) -> float:
        tf = Counter(self.doc_tokens[idx])
        s = 0.0
        for t in self.tokenizer(query):
            f = tf.get(t, 0)
            if not f:
                continue
            s += self._idf(t) * (f * (self.k1 + 1)) / (
                f + self.k1 * (1 - self.b + self.b * self.dl[idx] / self.avgdl))
        return s

    def search(self, query: str, top_k: int = 10) -> list[tuple[Chunk, float]]:
        scored = [(self.chunks[i], self.score(query, i)) for i in range(self.N)]
        scored.sort(key=lambda x: -x[1])
        return scored[:top_k]


# ---------- RRF 融合 ----------

def rrf_fuse(rankings: list[list[tuple[Chunk, float]]], k: int = 60,
             top_k: int = 10) -> list[tuple[Chunk, float]]:
    """Reciprocal Rank Fusion：score = Σ 1/(k + rank)。按 chunk.id 合并。"""
    acc: dict[str, float] = {}
    by_id: dict[str, Chunk] = {}
    for ranking in rankings:
        for rank, (chunk, _score) in enumerate(ranking, start=1):
            acc[chunk.id] = acc.get(chunk.id, 0.0) + 1.0 / (k + rank)
            by_id[chunk.id] = chunk
    fused = sorted(acc.items(), key=lambda x: -x[1])[:top_k]
    return [(by_id[cid], s) for cid, s in fused]


# ---------- 检索管线 ----------

class Reranker:
    """重排接口；默认直通。"""
    def rerank(self, query: str, results: list[tuple[Chunk, float]]) -> list[tuple[Chunk, float]]:
        return results


class RagPipeline:
    def __init__(self, chunks, embedder=None, reranker=None):
        self.chunks = chunks
        self.embedder = embedder or HashTfidfEmbedder()
        self.vindex = VectorIndex(self.embedder)
        self.vindex.build(chunks)
        self.bm25 = BM25()
        self.bm25.build(chunks)
        self.reranker = reranker or Reranker()

    def retrieve(self, query: str, mode: str = "hybrid", top_k: int = 10):
        if mode == "dense":
            res = self.vindex.search(query, top_k * 2)
        elif mode == "bm25":
            res = self.bm25.search(query, top_k * 2)
        elif mode == "hybrid":
            res = rrf_fuse([self.vindex.search(query, top_k * 2),
                            self.bm25.search(query, top_k * 2)], top_k=top_k * 2)
        else:
            raise ValueError(f"unknown mode {mode}")
        return self.reranker.rerank(query, res)[:top_k]


# ---------- 生成 ----------

def build_prompt(query: str, results: list[tuple[Chunk, float]],
                 min_score: float | None = None) -> str:
    """带引用与拒答指令的 prompt。results 为空时仍生成，模型应拒答。"""
    ctx = "\n\n".join(f"[资料{i+1}]（{c.doc_id} / {c.id}）\n{c.text}"
                      for i, (c, s) in enumerate(results)) or "（无检索结果）"
    return f"""你是金融文档问答助手。规则：
1. 仅根据【资料】回答，禁止使用资料外知识；
2. 每个事实后标注来源，如 [资料1]；
3. 资料不足以回答时，明确说"根据现有资料无法确认"，不得编造；
4. 数字、日期、条款编号必须与资料原文一致。

【资料】
{ctx}

【问题】{query}
"""


def should_refuse(results: list[tuple[Chunk, float]], threshold: float) -> bool:
    return not results or results[0][1] < threshold
