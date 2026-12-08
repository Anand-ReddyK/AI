# Vector DB RAG (Weeks 2–3)

Demonstrates persistent vector storage, semantic search, metadata payload filtering, and grounded Q&A using Qdrant Cloud, `SentenceTransformer` (`all-MiniLM-L6-v2`), and Groq.

## Learning Progression

- **Weeks 2–3 — Persistent Vector Databases**: Moves from the ephemeral in-memory embeddings in `../rag/` to a managed Qdrant collection (`knowledge`, 384-dimensional vectors) with structured payload filtering, preparing for the chunking and evaluation experiments in `../chunking_comparison_lab/`.

## Key Files & Symbols

- `learn_qdrant.py` — Connects to Qdrant Cloud, creates/populates the `knowledge` collection, and demonstrates:
  - `search(query, top_k=3)` — Dense semantic vector search.
  - `search_with_filter(query, query_filter=None, top_k=3)` — Metadata-filtered vector search.
  - `ask_llm(question, context)` — Grounded answer generation with Groq.
- `knowledge.json` / `knowledge.txt` — Sample knowledge base documents indexed into Qdrant.

## Prerequisites

- Python 3.10+ with `qdrant-client`, `sentence-transformers`, `groq`, and `python-dotenv` installed.
- Environment variables in `.env` or shell:
  - `QDRANT_URL`
  - `QDRANT_API_KEY`
  - `GROQ_API_KEY`

## How to Run

From this directory (`vector_db_rag/`):

```bash
python learn_qdrant.py
```

---

[← Back to Root README](../README.md)
