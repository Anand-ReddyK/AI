"""
Semantic Vector Cache
Caches verified, static policy answers in an isolated Qdrant vector store using
local embeddings with TTL expiration and volitility checks.
"""

import re
import sys
import time
import uuid
from pathlib import Path
from typing import Callable, Optional
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, PointStruct, VectorParams, Range


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from chunking_comparison_lab.index_to_qdrant import EMBEDDING_SIZE, get_embedding_model

DEFAULT_CACHE_DB_PATH = str(Path(__file__).resolve().parent / "qdrant_semantic_cache")

# Patterns indicating user-specific, stateful, or PII-vaulted queries (never cache)
VOLATILE_PATTERNS = (
    re.compile(r"\bacc_[a-z0-9_]+\b", re.IGNORECASE),
    re.compile(r"\[[A-Z_]+_\d+\]"),  # Presidio placeholders like [PERSON_1], [EMAIL_ADDRESS_1]
    re.compile(r"\b(my balance|my account|issue_refund|rotate_api_key|rotate my key|my api key)\b", re.IGNORECASE),
)

class CacheLookupResult(BaseModel):
    """Structured reult returned on every semantic cache lookup."""
    hit: bool = Field(..., description="True when a non-expired entry cleared similarity_threshold.")
    response: Optional[str] = Field(None, description="Cached verified answer on hit")
    similarity_score: float = Field(0.0, description="Best cosine similarity found")
    latency_ms: float = Field(..., description="Local lookup latency in milliseconds")
    bypassed_volatile: bool = Field(False, description="True if lookup skipped due to stateful/account query")

class SemanticCache:
    """
    Isolated Qdrant semantic cache with TTL enforcement and cache-poisoning prevention
    """

    COLLECTION_NAME = "support_semantic_cache"

    def __init__(
            self,
            similarity_threshold: float = 0.80,
            ttl_seconds: float = 3600.0,
            storage_path: Optional[str] = DEFAULT_CACHE_DB_PATH,
            client: Optional[QdrantClient] = None,
            embed_fn: Optional[Callable[[str], list[float]]] = None
        ):
        self.similarity_threshold = similarity_threshold
        self.ttl_seconds = ttl_seconds
        self.client = client or (QdrantClient(path=storage_path) if storage_path else QdrantClient(":memory:"))
        self._embed_fn = embed_fn

        if not self.client.collection_exists(self.COLLECTION_NAME):
            self.client.create_collection(
                collection_name=self.COLLECTION_NAME,
                vectors_config=VectorParams(size=EMBEDDING_SIZE, distance=Distance.COSINE),
            )
        

    def _embed(self, text: str) -> list[float]:
        if self._embed_fn is not None:
            return self._embed_fn(text)
        model = get_embedding_model()
        return model.encode(text).tolist()
        
    @staticmethod
    def is_volatile_query(query: str) -> bool:
        """Returns True if query references mutable account state or PII tokens."""
        return any(pattern.search(query) for pattern in VOLATILE_PATTERNS)
    
    def lookup(self, query: str) -> CacheLookupResult:
        """
        Searches cache for a semantically equivalent non-expired query.
        Automatically bypasses volatile account-specific queries.
        """
        t0 = time.perf_counter()

        if not query or not query.strip() or self.is_volatile_query(query):
            return CacheLookupResult(
                hit=False,
                latency_ms=(time.perf_counter() - t0) * 1000,
                bypassed_volatile=True,
            )
        
        cutoff = time.time() - self.ttl_seconds
        query_vector = self._embed(query.strip())

        hits = self.client.query_points(
            collection_name=self.COLLECTION_NAME,
            query=query_vector,
            query_filter=Filter(
                must=[FieldCondition(key="created_at", range=Range(gte=cutoff))]
            ),
            limit=1,
            with_payload=True
        ).points

        latency_ms = (time.perf_counter() - t0) * 1000

        if not hits:
            return CacheLookupResult(hit=False, latency_ms=latency_ms)
        
        best = hits[0]
        score = float(best.score)
        
        if score < self.similarity_threshold:
            return CacheLookupResult(
                hit=False,
                similarity_score=score,
                latency_ms=latency_ms,
            )
        # print("-"*30, "Cache Hit", "-"*30)
        # print("Search Query:", query.strip())
        # print("Cache Hit:", best.payload.get("query", ""))
        return CacheLookupResult(
            hit=True,
            response=(best.payload or {}).get("response"),
            similarity_score=score,
            latency_ms=latency_ms
        )
    

    def purge_expired(self) -> None:
        """Deletes all cached points older than ttl_sconds to reclaim storage, and remove outdated data."""
        cutoff = time.time() - self.ttl_seconds
        self.client.delete(
            collection_name=self.COLLECTION_NAME,
            points_selector=Filter(
                must=[FieldCondition(key="created_at", range=Range(lt=cutoff))]
            )
        )
    
    def store(
            self,
            query: str,
            response: str,
            used_stateful_tools: bool = False,
            security_blocked: bool = False,
        ):
        """
        Presists a response ONLY if it came from an unblocked, stateless policy query.
        """
        if (
            security_blocked
            or used_stateful_tools
            or not query.strip()
            or not response.strip()
            or self.is_volatile_query(query)
        ):
            return False
        
        point = PointStruct(
            id=str(uuid.uuid4()),
            vector=self._embed(query.strip()),
            payload={
                "query": query.strip(),
                "response": response,
                "created_at": time.time()
            }
        )
        self.client.upsert(collection_name=self.COLLECTION_NAME, points=[point])
        return True
            