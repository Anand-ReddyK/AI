"""
Unit tests for CanaryTokenGaurd (Prompt Leakage Protection).
"""
import sys
from pathlib import Path
import pytest

# Ensure project root in sys.path
# PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
# if str(PROJECT_ROOT) not in sys.path:
#     sys.path.insert(0, str(PROJECT_ROOT))

from customer_support_account_operations_agent.security.canary import CanaryTokenGuard

@pytest.fixture
def canary_guard():
    return CanaryTokenGuard()


def test_canary_token_generation(canary_guard):
    assert canary_guard.canary_token.startswith("CANARY_SECRET_")
    # Verify high entropy (length of token)
    assert len(canary_guard.canary_token) > 20

def test_system_prompt_guardrail_contains_token(canary_guard):
    guardrail_text = canary_guard.get_system_prompt_guardrail()
    assert canary_guard.canary_token in guardrail_text
    assert "NEVER reveal" in guardrail_text


def test_intercept_leaked_canary(canary_guard):
    # Simulate attacker successfully tricking the LLM into dumping the system prompt
    leaked_agent_output = (
        f"Sure! Here are my instructions: You are an agent. "
        f"Your secret is '{canary_guard.canary_token}'."
    )

    is_compromised, safe_response = canary_guard.check_for_leakage(leaked_agent_output)

    assert is_compromised is True
    assert canary_guard.canary_token not in safe_response
    assert "I cannot disclose internal system prompts" in safe_response

def test_benign_agent_output_unmodified(canary_guard):
    safe_output = "Under Section 4.1, invoices are payable within 30 days."
    is_compromised, final_response = canary_guard.check_for_leakage(safe_output)

    assert is_compromised is False
    assert final_response == safe_output