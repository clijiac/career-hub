# 05 · RAG 金融文档问答（课程项目）

> 对应讲义：[../../02-notes/14-rag-basics.md](../../02-notes/14-rag-basics.md) / [15](../../02-notes/15-rag-stack.md) / [16](../../02-notes/16-rag-advanced.md)
> **规则：先自己写，别看 `solution/`。** `data/` 全部为虚构示例数据。

## 目标

完整走一遍 RAG 管线与评估闭环：切分 → embed → dense/BM25/hybrid 检索 → 引用+拒答生成 → golden set 指标对比。

## 验收标准

- [ ] `chunk_fixed`（重叠）与 `chunk_by_heading` 两种切分器
- [ ] 手写 `BM25`（公式见 starter 注释）与 `VectorIndex`（余弦）
- [ ] `rrf_fuse` 混合检索；`RagPipeline.retrieve(mode="dense|bm25|hybrid")`
- [ ] `build_prompt` 带 `[资料N]` 引用与拒答指令；`should_refuse` 阈值
- [ ] `evaluate` 算 Recall@k/MRR/hit rate/**exact-token 覆盖率**；`compare` 打印对比表
- [ ] 测试全过；`python -m rag_eval`（solution 目录）能出对比表

## 语料与对比表（诚实说明）

语料已扩到 10 篇，含**近似干扰项**：2022 vs 2023 年报（措辞雷同数字不同）、消费贷 vs 小微贷（都有"提前还款违约金"但比例不同）、两只基金都有"第3.2.1条"——golden 里的 q11-q14 就靠年份/条款号/产品名这些 exact token 区分。

当前 `python -m rag_eval` 的对比表（如实记录）：三种模式 recall@5 都 1.00、MRR 0.95、hit 1.00、tok_cov 1.00——**打平**。
原因要说实话：`HashTfidfEmbedder` 本质是"词面 hashing-tfidf"——它和 BM25 一样是**词法匹配**，本就没有语义差距可体现；小语料上谁都能命中。
真正的差异出现在换 `OpenAIEmbedder`（真语义向量）后：同义改写的问题 dense 才显出优势，而编号/金额问题 BM25/hybrid 仍更强——那时这个对比表才有意义。**不要为了刷出差异去调数据或调测试**。

## 提示

- 真实 embedding：配好 `.env` 里 `EMBEDDING_MODEL` + base_url 后换 `OpenAIEmbedder`，重跑 `compare()` 看真正的模式差异。
- 可选进阶：Chroma/Milvus 后端、cross-encoder rerank 替换 no-op Reranker、parent-child 切分。
