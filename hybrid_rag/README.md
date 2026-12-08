# Hybrid RAG & Cross-Encoder Reranking (Week 4)

A two-stage retrieval pipeline combining **Dense Qdrant Vector Search** and **Sparse BM25 Keyword Search** via **Reciprocal Rank Fusion (RRF)**, followed by **Stage-2 Cross-Encoder Reranking**.

## Learning Progression

- **Week 4 — Production-Grade Retrieval**: Upgrades the dense-only vector search from `../chunking_comparison_lab/` to hybrid lexical + semantic retrieval with cross-encoder reranking.
- **Reused in Capstone Agent**: `../customer_support_account_operations_agent/retrieval/policy_retriever.py` (`PolicyRetriever`) directly imports and wraps `HybridRetriever` (`rrf_k=60`) and `Reranker` to retrieve and format grounded policy passages.

## Retrieval Architecture

1. **Stage 1 — Hybrid Search + RRF (`HybridRetriever`)**:
   - **Dense Search**: Encodes the query with `all-MiniLM-L6-v2` (via `get_embedding_model()`) and queries the local Qdrant collection (via `get_local_qdrant_client()`).
   - **Sparse Search**: Builds an in-memory `BM25Okapi` index from Qdrant point payloads using `simple_tokenizer(text)`.
   - **Reciprocal Rank Fusion (`rrf_combine`)**: Fuses dense and BM25 rankings using `RRF_SCORE = 1.0 / (rrf_k + rank)` with default `rrf_k = 60`.
2. **Stage 2 — Cross-Encoder Reranking (`Reranker`)**:
   - Re-scores Stage-1 candidate `[query, chunk_text]` pairs using `cross-encoder/ms-marco-MiniLM-L-6-v2` (`DEFAULT_RERANKER_MODEL`) for fine-grained token-level relevance and returns the top-k chunks.

## Key Files & Symbols

- `hybrid_retriever.py`:
  - `simple_tokenizer(text)`
  - `HybridRetriever` — `search_dense(query, limit=20)`, `search_bm25(query, limit=20)`, `rrf_combine(dense_results, bm25_results, limit)`, `search_hybrid(query, limit=5, candidate_pool_size=25)`
- `reranker.py`:
  - `DEFAULT_RERANKER_MODEL` (`"cross-encoder/ms-marco-MiniLM-L-6-v2"`)
  - `Reranker` — `rerank(query, candidates, top_k=4)`
- `test_hybrid.py` — Compares Dense, BM25, and Hybrid RRF top matches (`main()`).
- `test_reranker.py` — Compares Stage-1 Hybrid RRF candidates against Stage-2 Cross-Encoder reranked winners (`main()`).

## Prerequisites

- Python 3.10+ with `qdrant-client`, `sentence-transformers`, and `rank-bm25` installed.
- A populated local Qdrant collection in `../local_qdrant_db` (the test scripts default to `COLLECTION_NAME = "doc_covid-6-page-rag_pdf"`, which can be indexed via `../chunking_comparison_lab/`).

## How to Run

From this directory (`hybrid_rag/`):

```bash
python test_hybrid.py
python test_reranker.py
```

---

[← Back to Root README](../README.md)
