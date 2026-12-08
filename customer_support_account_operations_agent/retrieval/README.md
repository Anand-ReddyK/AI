# Retrieval Subsystem (`retrieval/`)

Structure-aware policy PDF ingestion and hybrid RAG retrieval (Dense + BM25 with Reciprocal Rank Fusion and cross-encoder reranking) grounding billing and legal answers in the HubSpot Terms of Service.

## Key Files & Symbols

- [`ingest_policies.py`](ingest_policies.py) — `ingest()`, `POLICY_PDF_PATH` (`policies/HubSpot ToS April 14, 2026.pdf`), `COLLECTION_NAME` (`"billing_policies"`):
  - Runs `extract_and_chunk_structure_aware()` (`chunk_size=800`, `overlap=100`) from `chunking_comparison_lab`.
  - Indexes formatted chunks into local Qdrant (`index_chunks_to_local_qdrant()`) under the `billing_policies` collection.
  - Saves the chunked JSON artifact to [`../chunked_data/hubspot_policies_chunks.json`](../chunked_data/hubspot_policies_chunks.json).
- [`policy_retriever.py`](policy_retriever.py) — `PolicyRetriever(use_reranker=True)`:
  - Wraps `HybridRetriever` (`rrf_k=60`, `limit=15`) and `Reranker` from `hybrid_rag`.
  - `retrieve(query, top_k=5)` executes hybrid Dense + BM25 search, applies cross-encoder reranking, and formats passages with page number, `header_path`, and `chunk_type` metadata.

## Connections to the Capstone

- [`../tools/policy_tools.py`](../tools/policy_tools.py) wraps `PolicyRetriever` in the `search_billing_policy` LangChain tool used by all agents (`raw`, `hardened`, `optimized`, and `conversational`).
- Reuses `chunking_comparison_lab` and `hybrid_rag` modules from the parent workspace.

## Running Ingestion

Index the HubSpot ToS PDF into local Qdrant from the repository root (`/mnt/Storage/Projects/AI`):

```bash
python -m customer_support_account_operations_agent.retrieval.ingest_policies
```

---

[← Back to Project Overview](../README.md)
