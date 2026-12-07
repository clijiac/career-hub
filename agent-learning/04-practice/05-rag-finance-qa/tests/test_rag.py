"""05-rag-finance-qa 测试：离线（HashTfidfEmbedder + 手写 BM25）。"""
from pathlib import Path

import pytest

from rag_eval import (evaluate, load_golden, mrr, recall_at_k, token_coverage)
from rag_lib import (BM25, Chunk, HashTfidfEmbedder, RagPipeline,
                     build_prompt, chunk_by_heading, chunk_fixed,
                     load_corpus, rrf_fuse, should_refuse)

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="module")
def corpus():
    return load_corpus(DATA)


@pytest.fixture(scope="module")
def chunks(corpus):
    return [c for d, t in corpus for c in chunk_by_heading(t, d)]


@pytest.fixture(scope="module")
def pipe(chunks):
    return RagPipeline(chunks, embedder=HashTfidfEmbedder())


@pytest.fixture(scope="module")
def golden():
    return load_golden(DATA / "golden.jsonl")


def test_loader(corpus):
    assert len(corpus) >= 7
    assert all(doc.endswith(".md") for doc, _ in corpus)


def test_chunk_fixed_invariants():
    text = "x" * 500
    chunks = chunk_fixed(text, "d.md", size=200, overlap=40)
    assert len(chunks) > 1
    assert all(len(c.text) <= 200 for c in chunks)
    # 相邻块应有重叠内容
    assert chunks[0].text[-10:] in chunks[1].text or len(chunks) == 1


def test_chunk_by_heading():
    chunks = chunk_by_heading("# T\nintro\n## A\nbody a\n## B\nbody b", "d.md")
    assert len(chunks) == 3
    assert chunks[1].meta["section"] == "A"
    assert "body b" in chunks[2].text


def test_bm25_exact_term_wins():
    chunks = [
        Chunk(id="a", doc_id="a.md", text="第3.2.1条 固定收益类资产不低于80%"),
        Chunk(id="b", doc_id="b.md", text="今天天气很好适合散步"),
        Chunk(id="c", doc_id="c.md", text="投资股票债券基金混合"),
    ]
    bm = BM25(); bm.build(chunks)
    res = bm.search("3.2.1 固定收益", top_k=3)
    assert res[0][0].id == "a"           # 精确条款编号命中第一


def test_rrf_math():
    a, b = Chunk(id="a", doc_id="a", text="x"), Chunk(id="b", doc_id="b", text="y")
    fused = rrf_fuse([[(a, 9.0), (b, 8.0)], [(b, 7.0), (a, 6.0)]], k=60)
    # a: 1/61 + 1/62; b: 1/62 + 1/61 —— 相等
    assert abs(fused[0][1] - fused[1][1]) < 1e-9
    # 单路 rank1 → 1/61
    single = rrf_fuse([[(a, 1.0)]], k=60)
    assert abs(single[0][1] - 1 / 61) < 1e-9


def test_metrics_handcomputed():
    chunks = [Chunk(id="1", doc_id="a.md", text="x"),
              Chunk(id="2", doc_id="b.md", text="y"),
              Chunk(id="3", doc_id="c.md", text="z")]
    assert recall_at_k(chunks, ["a.md", "c.md"], 3) == pytest.approx(1.0)
    assert recall_at_k(chunks, ["a.md", "c.md"], 1) == pytest.approx(0.5)
    assert mrr(chunks, ["b.md"], 3) == pytest.approx(0.5)
    assert mrr(chunks, ["nope.md"], 3) == 0.0
    assert token_coverage(chunks, ["x", "y", "q"], 3) == pytest.approx(2 / 3)
    assert token_coverage(chunks, ["x"], 1) == 1.0


def test_hybrid_beats_dense_on_key_tokens(pipe, golden):
    """编号/金额类问题：hybrid 的 token 覆盖率应 ≥ dense（原帖核心优化点）。"""
    key_qs = [g for g in golden if g["answerable"] and g["key_tokens"]]
    dense = evaluate(pipe, key_qs, "dense", k=5)
    hybrid = evaluate(pipe, key_qs, "hybrid", k=5)
    assert hybrid["token_cov"] >= dense["token_cov"]


def test_bm25_helps_clause_queries(pipe):
    res = pipe.retrieve("第3.2.1条 投资范围", mode="hybrid", top_k=3)
    assert any("fund-prospectus" in c.doc_id for c, _ in res)


def test_prompt_has_citation_and_refusal(pipe):
    res = pipe.retrieve("营业收入", mode="hybrid", top_k=3)
    p = build_prompt("x", res)
    assert "[资料1]" in p and "无法确认" in p


def test_should_refuse():
    c = Chunk(id="x", doc_id="x", text="x")
    assert should_refuse([(c, 0.1)], 0.5)
    assert not should_refuse([(c, 0.9)], 0.5)
    assert should_refuse([], 0.5)
