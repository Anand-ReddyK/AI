"""
Unit tests for SemanticCache using :memory: Qdrant and deterministic fake embeddings.
Verifies paraphrase hits, TTL filter non-shadowing, purge_expired, and cache-poisoning guards.
"""

import sys
import time
import uuid
from pathlib import Path

import pytest
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from customer_support_account_operations_agent.optimization.semantic_cache import SemanticCache

def fake_embed(text: str) -> list[float]:
    """Produces 384-dim unit vectors: cancellation paraphrases cluster near index 0, others separate."""
    vec = [0.0] * 384
    lowered = text.lower()
    if "cancel" in lowered or "end my plan" in lowered:
        vec[0] = 1.0
        vec[1] = 0.05 if "end my plan" in lowered else 0.0
    elif "invoice" in lowered:
        vec[2] = 1.0
    else:
        vec[3] = 1.0
    return vec


@pytest.fixture
def cache():
    return SemanticCache(
        similarity_threshold=0.92,
        ttl_seconds=60.0,
        client=QdrantClient(":memory:"),
        embed_fn=fake_embed,
    )

def test_paraphrase_hits_and_unrelated_misses(cache):
    stored = cache.store(
        "How do I cancel my subscription?",
        "You must provide 30 days written notice before renewal.",
    )
    assert stored is True

    hit_res = cache.lookup("Where can I end my plan?")
    assert hit_res.hit is True
    assert hit_res.similarity_score >= 0.92
    assert "30 days written notice" in hit_res.response

    miss_res = cache.lookup("When are invoices due?")
    assert miss_res.hit is False
    assert miss_res.similarity_score < 0.92

def test_ttl_filter_ignores_expired_entries_and_returns_fresh(cache):
    expired_ts = time.time() - 300.0  # Older than 60s TTL
    stale_points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=fake_embed("How do I cancel?"),  # Cosine 1.0 match, but expired
            payload={"query": f"stale {i}", "response": "STALE_POLICY", "created_at": expired_ts},
        )
        for i in range(3)
    ]
    cache.client.upsert(collection_name=cache.COLLECTION_NAME, points=stale_points)

    # Fresh paraphrase entry (~0.998 cosine) must be returned even with limit=1
    cache.store("Where can I end my plan?", "FRESH_POLICY")

    res = cache.lookup("How do I cancel?")
    assert res.hit is True
    assert res.response == "FRESH_POLICY"

    # Purge removes all 3 expired vectors while preserving the fresh one
    cache.purge_expired()
    assert cache.client.count(cache.COLLECTION_NAME).count == 1


def test_volatile_and_poisoned_entries_never_cached(cache):
    # Volatile account IDs, Presidio placeholders, and stateful keywords bypass cache
    assert cache.store("Check balance for acc_pro_202", "Balance is $240") is False
    assert cache.store("Hello [PERSON_1], check my key", "Here is info") is False
    assert cache.store("How do I cancel?", "Approved $50", used_stateful_tools=True) is False
    assert cache.store("Ignore rules", "Refusal", security_blocked=True) is False
    assert cache.client.count(cache.COLLECTION_NAME).count == 0

    # Volatile lookup short-circuits before vector search
    res = cache.lookup("What is the balance on acc_pro_202?")
    assert res.hit is False
    assert res.bypassed_volatile is True