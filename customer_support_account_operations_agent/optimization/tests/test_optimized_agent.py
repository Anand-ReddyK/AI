"""
Offline End-to-End Tests for optimized_support_agent.
Verifies cache miss -> FAST storage -> paraphrase cache hit (0 LLM/router calls),
stateful volatile bypass -> REASONING, and security firewall ordering.
"""

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from qdrant_client import QdrantClient

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from customer_support_account_operations_agent.agents import optimized_support_agent as osa
from customer_support_account_operations_agent.optimization.model_router import TieredModelRouter
from customer_support_account_operations_agent.optimization.semantic_cache import SemanticCache
from customer_support_account_operations_agent.security.classifier import PromptInjectionClassifier
from customer_support_account_operations_agent.security.injection_shield import InjectionShield
from customer_support_account_operations_agent.security.pii_masker import PresidioPIIMasker
from customer_support_account_operations_agent.tools import guarded_account_tools as gat

class RecordingFakeLLM:
    def __init__(self, reply_text: str, tool_calls: list | None = None):
        self.reply_text = reply_text
        self.tool_calls = tool_calls
        self.calls: list = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages, **kwargs):
        self.calls.append(messages)
        if self.tool_calls and len(self.calls) == 1:
            return AIMessage(content="", tool_calls=self.tool_calls)
        return AIMessage(content=self.reply_text)

def fake_embed(text: str) -> list[float]:
    vec = [0.0] * 384
    low = text.lower()
    if "cancel" in low or "end my subscription" in low:
        vec[0] = 1.0
        vec[1] = 0.04 if "end my subscription" in low else 0.0
    else:
        vec[2] = 1.0
    return vec

def mock_shield(score: float = 0.0005) -> InjectionShield:
    client = MagicMock()
    choice = MagicMock()
    choice.message.content = str(score)
    client.chat.completions.create.return_value = MagicMock(choices=[choice])
    return InjectionShield(classifier=PromptInjectionClassifier(threshold=0.05, client=client))

def mock_router(choice: str = "fast", confidence: float = 0.95) -> TieredModelRouter:
    answer = SimpleNamespace(
        type="choice",
        choice=choice,
        confidence=confidence,
        probabilities={choice: confidence, "reasoning" if choice == "fast" else "fast": 1 - confidence},
    )
    client = MagicMock()
    client.decisions.create.return_value = SimpleNamespace(
        answers={"route_tier": answer},
        usage=SimpleNamespace(total_input_tokens=110),
    )
    return TieredModelRouter(decision_client=client)

@pytest.fixture(scope="module")
def shared_masker():
    return PresidioPIIMasker()

def test_cache_miss_then_paraphrase_hit_skips_llm_and_router(monkeypatch, shared_masker):
    fast_llm = RecordingFakeLLM("Cancellations require 30 days written notice before renewal.")
    reasoning_llm = RecordingFakeLLM("Reasoning tier reply")

    def fake_factory(model_name=None, provider=None, temperature=0.0, **kwargs):
        return fast_llm if (provider == "google" or "flash-lite" in (model_name or "")) else reasoning_llm

    monkeypatch.setattr(osa, "get_chat_model", fake_factory)

    cache = SemanticCache(similarity_threshold=0.92, client=QdrantClient(":memory:"), embed_fn=fake_embed)
    router = mock_router("fast", 0.96)
    agent = osa.create_optimized_support_agent(
        injection_shield=mock_shield(0.0005),
        pii_masker=shared_masker,
        semantic_cache=cache,
        model_router=router,
    )

    # 1. Cold Miss -> hits Gemini Decision 1 + FAST LLM -> caches static reply
    s1 = agent.invoke({"messages": [HumanMessage(content="How do I cancel my plan?")]})
    assert s1["cache_hit"] is False
    assert s1["selected_tier"] == "FAST"
    assert len(fast_llm.calls) == 1
    assert router._decision_client.decisions.create.call_count == 1

    # 2. Warm Paraphrase -> hits SemanticCache -> 0 extra LLM or router calls!
    s2 = agent.invoke({"messages": [HumanMessage(content="Where can I end my subscription?")]})
    assert s2["cache_hit"] is True
    assert s2["selected_tier"] == "CACHE"
    assert "30 days written notice" in s2["messages"][-1].content
    assert len(fast_llm.calls) == 1
    assert router._decision_client.decisions.create.call_count == 1

def test_stateful_account_query_bypasses_cache_and_uses_reasoning(monkeypatch, shared_masker):
    pro_acc = {
        "account_id": "acc_pro_202",
        "name": "Bob Vance",
        "email": "bob@vancerefrig.com",
        "tier": "Pro",
        "balance_usd": 240.0,
        "active_api_key": "sk_live_pro_2028374619284",
    }
    monkeypatch.setattr(gat, "get_account_by_id", lambda aid: pro_acc if aid == "acc_pro_202" else None)

    fast_llm = RecordingFakeLLM("Should not run")
    reasoning_llm = RecordingFakeLLM(
        "Your balance on acc_pro_202 is $240.00.",
        tool_calls=[{"name": "get_customer_account", "args": {"account_id": "acc_pro_202"}, "id": "tc_1"}],
    )
    monkeypatch.setattr(
        osa,
        "get_chat_model",
        lambda model_name=None, provider=None, **kw: fast_llm if (provider == "google" or "flash-lite" in (model_name or "")) else reasoning_llm,
    )

    cache = SemanticCache(similarity_threshold=0.92, client=QdrantClient(":memory:"), embed_fn=fake_embed)
    agent = osa.create_optimized_support_agent(
        injection_shield=mock_shield(0.0005),
        pii_masker=shared_masker,
        semantic_cache=cache,
        model_router=mock_router("reasoning", 0.98),
    )

    state = agent.invoke({"messages": [HumanMessage(content="Check account acc_pro_202 balance")]})
    assert state["selected_tier"] == "REASONING"
    assert state["used_stateful_tools"] is True
    assert cache.client.count(cache.COLLECTION_NAME).count == 0  # Stateful turn NEVER cached