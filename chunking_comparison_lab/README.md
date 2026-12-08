# Chunking Comparison Lab (Week 3)

An experimental lab for comparing document chunking strategies, indexing chunks into local or cloud Qdrant, evaluating retrieval quality against a golden dataset with an LLM judge, and interacting with a Structure-Aware RAG v1 Streamlit app.

## Learning Progression

- **Week 3 — Chunking & Retrieval Evaluation**: Investigates how chunking choices (fixed-size vs. recursive page-aware vs. structure-aware markdown/table-preserving) affect retrieval recall and answer quality, and establishes the local Qdrant store (`../local_qdrant_db`) reused by `../hybrid_rag/`.

## Key Files & Symbols

- `config.py` — Central configuration for collection names (`COLL_COVID_6PAGE_NAIVE`, `COLL_COVID_6PAGE_RECURSIVE`, `COLL_COVID_6PAGE_STRUCTURE`, `LOCAL_COLL_COVID_6PAGE`), `LOCAL_VECTOR_STORE_PATH`, and `GOLDEN_DATASET_COVID_6PAGE`.
- `strategies/` — Chunking implementations:
  - `naive_chunking.py`: `extract_raw_text(pdf_path)`, `naive_fixed_chuncking(text, chunk_size, overlap)`
  - `recursive_chunking.py`: `extract_and_chunk_by_page(pdf_path, chunck_size, overlap)`
  - `structure_aware_chunking.py`: `is_table_chunk(text)`, `split_markdown_table_with_context(...)`, `extract_tables_and_text_blocks(section_text)`, `extract_and_chunk_structure_aware(...)`
- `index_to_qdrant.py` — Embeds chunks with `all-MiniLM-L6-v2` (384 dims) and indexes to local or cloud Qdrant: `get_embedding_model()`, `get_local_qdrant_client(storage_path)`, `index_chunks_to_local_qdrant(...)`, `upload_json_to_qdrant(...)`, `search_chunks(...)`, `upload_strategy_to_qdrant(collection_name, json_path)`.
- `evaluate_retrieval.py` — Evaluates strategies against `golden_dataset/covid_6page.json`: `retrieve_context(...)`, `compute_fact_coverage(...)`, `generate_rag_answer(...)`, `evaluation_with_llm_judge(...)`, `load_golden_dataset()`, `evaluate_strategy(...)`.
- `rag_engine.py` — Streaming RAG generation via Groq: `get_groq_model()`, `build_rag_prompt(query, retrieved_chunks)`, `query_rag_stream(...)`.
- `app.py` — Streamlit UI ("RAG v1 - Structure-Aware Document Q&A Agent") with `sanitize_collection_name(name)`.

## Prerequisites

- Python 3.10+ with `qdrant-client`, `sentence-transformers`, `groq`, `streamlit`, `python-dotenv`, and PDF parsing dependencies installed.
- Environment variables in `.env` or shell:
  - `GROQ_API_KEY` (required for `app.py`, `rag_engine.py`, `evaluate_retrieval.py`)
  - `QDRANT_URL` and `QDRANT_API_KEY` (required when indexing/evaluating against Qdrant Cloud)
- Local Qdrant persistence defaults to `../local_qdrant_db` (used by `app.py` and `get_local_qdrant_client()`).

## How to Run

From this directory (`chunking_comparison_lab/`):

```bash
# Launch the Structure-Aware Document Q&A Streamlit app
python -m streamlit run app.py

# Index chunked datasets to Qdrant
python index_to_qdrant.py

# Run retrieval & LLM-judge evaluation across strategies
python evaluate_retrieval.py
```

---

[← Back to Root README](../README.md)
