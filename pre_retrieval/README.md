# Pre-Retrieval (`pre_retrieval/`)

Pre-retrieval enrichment and query transformation techniques for improving RAG recall and precision **before** and **at** retrieval time (Week 4, Milestone 4.3).

## Learning Progression Fit

- **Week 4 (Milestone 4.3)**: Solves two core naive-RAG failure modes:
  1. **Orphaned chunks** that lose document/section context during chunking — addressed via Anthropic-style **Contextual Retrieval** (`ContextualEnricher`).
  2. **Vague, conversational, or multi-hop queries** that underperform in single-pass dense/hybrid search — addressed via **Query Transformation** (`QueryTransformer`: rewriting, HyDE, and multi-query decomposition).

## Key Files & Symbols

- [`contextual_retrival.py`](./contextual_retrival.py) *(note exact filename spelling)*
  - `ContextualEnricher`: Uses Groq (`openai/gpt-oss-20b` by default) to generate 50–80 token situational context for a chunk and prepend it before indexing (`generate_chunk_context`, `enrich_chunks`).
- [`query_transformer.py`](./query_transformer.py)
  - `QueryTransformer`: Implements `rewrite_query` (pronoun/history resolution), `generate_hyde_document` (Hypothetical Document Embeddings), and `decompose_query` (sub-query splitting).
- [`test_contextual_retrieval.py`](./test_contextual_retrieval.py)
  - `test_single_chunk_context()`, `test_batch_enrichment()`: Demonstrates contextual prepending on sample chunks.
- [`test_query_transformer.py`](./test_query_transformer.py)
  - `test_rewrite_query()`, `test_hyde_query()`, `test_decompose_query()`, `main()`: Evaluates query transformations against `HybridRetriever`.

## Prerequisites

- **Environment variables**: `GROQ_API_KEY` (set in `.env` or environment).
- **Local Qdrant collection** (for `test_query_transformer.py`): `doc_covid-6-page-rag_pdf` populated via `hybrid_rag.hybrid_retriever.HybridRetriever`.

## How to Run

Run from the repository root:

```bash
python pre_retrieval/test_contextual_retrieval.py
python pre_retrieval/test_query_transformer.py
```

---

[← Back to Root README](../README.md)
