# RAG Fundamentals (Week 2)

Minimal, in-memory Retrieval-Augmented Generation (RAG) scripts progressing from basic keyword/context lookup to local dense embeddings with cosine similarity and a full retrieve-then-generate pipeline with Groq.

## Learning Progression

- **Week 2 — In-Memory RAG**: Introduces the core retrieval and grounding loop using local `SentenceTransformer` embeddings (`all-MiniLM-L6-v2`) and NumPy cosine similarity, setting the stage for persistent vector storage in `../vector_db_rag/`.

## Key Files & Symbols

- `rag_intro.py` — Basic retrieval and LLM Q&A using `retrive_info(question)` and `ask_llm(question)`.
- `embed_rag.py` — Generates sentence embeddings and computes similarity with `consine_similarity(a, b)` (no LLM call).
- `full_rag.py` — Complete in-memory RAG pipeline combining `all-MiniLM-L6-v2` embeddings, `consine_similarity(a, b)`, `retrieve(qembedding)`, and `ask_llm(question)` (via Groq `openai/gpt-oss-20b`).

## Prerequisites

- Python 3.10+ with `sentence-transformers`, `numpy`, `groq`, and `python-dotenv` installed.
- Environment variable in `.env` or shell (required for `rag_intro.py` and `full_rag.py`):
  - `GROQ_API_KEY`

## How to Run

From this directory (`rag/`):

```bash
python rag_intro.py
python embed_rag.py
python full_rag.py
```

---

[← Back to Root README](../README.md)
