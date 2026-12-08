# Evaluation (`evaluation/`)

Quantitative RAG benchmarking pipeline using **RAGAS** (Phase 4 of the learning methodology, Week 4–7).

## Learning Progression Fit

- **Weeks 4–7 (Quantitative Evaluation)**: Replaces subjective "vibe checks" with automated, reproducible RAG metrics across retrieval and generation:
  - **Retriever**: `context_precision`, `context_recall`
  - **Generator**: `faithfulness`, `answer_relevancy`
- Evaluates the RAG v2 pipeline (`HybridRetriever` $\to$ Cross-Encoder `Reranker` $\to$ Groq generator) against a golden dataset (`GOLDEN_DATASET_COVID_6PAGE`) and logs results to CSV.

## Key Files & Symbols

- [`eval_rags.py`](./eval_rags.py)
  - `generate_answer_with_groq(groq_client, query, contexts)`: Generates grounded answers using Groq (`openai/gpt-oss-20b`).
  - `run_ragas_benchmark(max_test_samples=4)`: Runs Hybrid retrieval + Cross-Encoder reranking, evaluates with `ragas.evaluate(...)` using `utils.llm_provider.get_eval_llm()` and `HuggingFaceEmbeddings("all-MiniLM-L6-v2")`, and exports scores.
- [`ragas_scorecard.csv`](./ragas_scorecard.csv): Saved RAGAS evaluation scorecard with per-question contexts, responses, references, and metric scores.

## Prerequisites

- **Environment variables**:
  - `GROQ_API_KEY` (required for answer generation in `eval_rags.py`).
  - `AI_PROVIDER` and corresponding provider key (`GOOGLE_API_KEY`, `GROQ_API_KEY`, or `OPENCODE_API_KEY`) for `get_eval_llm()`.
- **Local Qdrant collection**: `COLL_COVID_6PAGE_STRUCTURE` at `LOCAL_VECTOR_STORE_PATH` (configured in `chunking_comparison_lab/config.py`), along with `GOLDEN_DATASET_COVID_6PAGE`.

## How to Run

Run from the repository root:

```bash
python evaluation/eval_rags.py
```

---

[← Back to Root README](../README.md)
