"""
Unit and optional live integration tests for TieredModelRouter (gemini-decision-1).
"""

import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from customer_support_account_operations_agent.optimization.model_router import (
    TieredModelRouter,
)

def make_mock_decision_client(choice: str, confidence: float, total_input_tokens: int = 120):
    probs = {
        choice: confidence,
        "reasoning" if choice == "fast" else "fast": round(1.0 - confidence, 4),
    }
    answer = SimpleNamespace(type="choice", choice=choice, confidence=confidence, probabilities=probs)
    response = SimpleNamespace(
        answers={"route_tier": answer},
        usage=SimpleNamespace(total_input_tokens=total_input_tokens, total_output_tokens=0),
    )
    client = MagicMock()
    client.decisions.create.return_value = response
    return client


def test_greetings_bypass_decision_api_locally():
    mock_client = make_mock_decision_client("fast", 0.99)
    router = TieredModelRouter(decision_client=mock_client)

    decision = router.route("Hello!")
    assert decision.tier == "FAST"
    assert decision.routing_latency_ms < 5.0
    mock_client.decisions.create.assert_not_called()


def test_high_confidence_fast_vs_low_confidence_failsafe():
    high_conf_router = TieredModelRouter(decision_client=make_mock_decision_client("fast", 0.94))
    res_fast = high_conf_router.route("What constitutes Free Services?")
    assert res_fast.tier == "FAST"
    assert res_fast.confidence == pytest.approx(0.94)

    # Even if model picks 'fast', confidence < 0.70 must fail safe to REASONING
    low_conf_router = TieredModelRouter(
        confidence_threshold=0.70,
        decision_client=make_mock_decision_client("fast", 0.58),
    )
    res_escalated = low_conf_router.route("Ambiguous billing question")
    assert res_escalated.tier == "REASONING"
    assert "fail-safe escalated" in res_escalated.reason


def test_reasoning_route_and_api_error_fallback():
    mock_client = make_mock_decision_client("reasoning", 0.96, total_input_tokens=180)
    router = TieredModelRouter(decision_client=mock_client)

    res = router.route("Can my finance team deduct taxes from our bill before sending payment?")
    assert res.tier == "REASONING"
    assert res.decision_input_tokens == 180

    # Transient API error fails safe to REASONING rather than crashing
    broken_client = MagicMock()
    broken_client.decisions.create.side_effect = RuntimeError("Network timeout")
    safe_router = TieredModelRouter(decision_client=broken_client)
    fallback = safe_router.route("Check account issue")
    assert fallback.tier == "REASONING"
    assert "failed safe" in fallback.reason


@pytest.mark.skipif(
    not os.getenv("GOOGLE_API_KEY"),
    reason="Live Gemini Decision 1 test requires GOOGLE_API_KEY",
)
def test_live_gemini_decision_1_semantic_routing():
    """Verifies real semantic routing without relying on exact keywords."""
    router = TieredModelRouter()

    simple_faq = router.route("What is the standard length of a Free trial?")
    assert simple_faq.tier == "FAST"

    # Paraphrased tax/invoice scenario with NO 'refund' or 'withholding' keyword
    complex_paraphrase = router.route(
        "My finance team wants to take local taxes off our pending bill before paying — "
        "how long do we have to send the government receipt?"
    )
    assert complex_paraphrase.tier == "REASONING"