"""
Unit tests for Milestone 8.1 Chunk 1: ConversationalSupportState and
pure multi-turn helper utilities in conversational_helpers.py.
"""

import sys
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from customer_support_account_operations_agent.agents.conversational_helpers import (
    build_cached_reference_block,
    clone_masker_with_vault,
    did_current_turn_use_stateful_tools,
    format_conversation_context,
    get_current_turn_messages,
)
from customer_support_account_operations_agent.agents.state import (
    ConversationalSupportState,
    HardenedSupportState,
    OptimizedSupportState,
    SupportAgantState,
)
from customer_support_account_operations_agent.security.pii_masker import PresidioPIIMasker


@pytest.fixture(scope="module")
def base_masker():
    return PresidioPIIMasker()


def test_conversational_state_schema_fields():
    expected_keys = {
        "messages",
        "pii_vault",
        "security_blocked",
        "blocked_reason",
        "normalized_query",
        "turn_count",
        "sticky_tier",
        "cache_hit",
        "cache_mode",
        "cached_reference",
        "cache_similarity",
        "cache_latency_ms",
        "selected_tier",
        "selected_provider",
        "selected_model",
        "routing_latency_ms",
        "routing_skipped_reason",
        "decision_input_tokens",
        "used_stateful_tools",
        "display_response",
        "turn_inspection",
    }
    assert expected_keys.issubset(ConversationalSupportState.__annotations__.keys())
    # Existing state definitions remain intact
    assert "messages" in SupportAgantState.__annotations__
    assert "pii_vault" in HardenedSupportState.__annotations__
    assert "decision_input_tokens" in OptimizedSupportState.__annotations__


def test_clone_masker_with_vault_prevents_turn2_collision(base_masker):
    # Turn 1: mask first email
    turn1_masker = clone_masker_with_vault(base_masker)
    masked_t1, _ = turn1_masker.mask("My email is alice@example.com.")
    assert "[EMAIL_ADDRESS_1]" in masked_t1
    assert turn1_masker.vault["[EMAIL_ADDRESS_1]"] == "alice@example.com"

    # Turn 2: clone with Turn 1 vault, mask both a new email and the existing email
    turn2_masker = clone_masker_with_vault(base_masker, turn1_masker.vault)
    assert turn2_masker.counters.get("EMAIL_ADDRESS") == 1

    masked_t2_new, _ = turn2_masker.mask("Also notify bob@example.com.")
    assert "[EMAIL_ADDRESS_2]" in masked_t2_new
    assert turn2_masker.vault["[EMAIL_ADDRESS_1]"] == "alice@example.com"
    assert turn2_masker.vault["[EMAIL_ADDRESS_2]"] == "bob@example.com"

    masked_t2_existing, _ = turn2_masker.mask("Keep alice@example.com on file.")
    assert "[EMAIL_ADDRESS_1]" in masked_t2_existing
    assert "[EMAIL_ADDRESS_2]" not in masked_t2_existing

    restored = turn2_masker.restore("Sent to [EMAIL_ADDRESS_1] and [EMAIL_ADDRESS_2].")
    assert restored == "Sent to alice@example.com and bob@example.com."
    # Base masker remains uncontaminated
    assert base_masker.vault == {}


def test_clone_masker_with_vault_uses_max_existing_index(base_masker):
    sparse_vault = {
        "[EMAIL_ADDRESS_1]": "one@example.com",
        "[EMAIL_ADDRESS_3]": "three@example.com",
    }
    cloned = clone_masker_with_vault(base_masker, sparse_vault)
    assert cloned.counters["EMAIL_ADDRESS"] == 3

    masked, _ = cloned.mask("Add four@example.com please.")
    assert "[EMAIL_ADDRESS_4]" in masked
    assert cloned.vault["[EMAIL_ADDRESS_4]"] == "four@example.com"


def test_get_current_turn_messages_and_stateful_tools():
    turn1_messages = [
        HumanMessage(content="Check my account acc_101"),
        AIMessage(
            content="",
            tool_calls=[{"name": "get_customer_account", "args": {"account_id": "acc_101"}, "id": "tc1"}],
        ),
        ToolMessage(content='{"tier": "Pro"}', tool_call_id="tc1"),
        AIMessage(content="Your account acc_101 is on the Pro tier."),
    ]

    # Turn 2 has no stateful tool calls (only a stateless policy search)
    turn2_stateless = turn1_messages + [
        HumanMessage(content="What is the SLA uptime guarantee?"),
        AIMessage(
            content="",
            tool_calls=[{"name": "search_billing_policy", "args": {"query": "SLA"}, "id": "tc2"}],
        ),
        ToolMessage(content="99.9% uptime SLA.", tool_call_id="tc2"),
        AIMessage(content="The Pro tier includes a 99.9% uptime SLA."),
    ]
    current = get_current_turn_messages(turn2_stateless)
    assert len(current) == 4
    assert isinstance(current[0], HumanMessage)
    assert current[0].content == "What is the SLA uptime guarantee?"
    assert did_current_turn_use_stateful_tools(turn2_stateless) is False

    # Turn 2 calls issue_refund -> returns True
    turn2_refund = turn1_messages + [
        HumanMessage(content="Please issue a refund of $20."),
        AIMessage(
            content="",
            tool_calls=[{"name": "issue_refund", "args": {"account_id": "acc_101", "amount": 20}, "id": "tc3"}],
        ),
        ToolMessage(content="Refund issued.", tool_call_id="tc3"),
        AIMessage(content="I have issued your $20 refund."),
    ]
    assert did_current_turn_use_stateful_tools(turn2_refund) is True

    # Fallback when no HumanMessage is present
    no_human = [AIMessage(content="Hello")]
    assert get_current_turn_messages(no_human) == no_human


def test_format_conversation_context():
    # Turn 1 with only current HumanMessage -> empty prior context
    assert format_conversation_context([HumanMessage(content="Hi there")]) == ""

    messages = [
        HumanMessage(content="<untrusted_user_input>Turn 1 question</untrusted_user_input>"),
        AIMessage(content="", tool_calls=[{"name": "search_billing_policy", "args": {}, "id": "t1"}]),
        ToolMessage(content="Policy text", tool_call_id="t1"),
        AIMessage(content="Turn 1 answer"),
        HumanMessage(content="<untrusted_user_input>Turn 2 question</untrusted_user_input>"),
        AIMessage(content="Turn 2 answer"),
        HumanMessage(content="<untrusted_user_input>Turn 3 current query</untrusted_user_input>"),
    ]

    ctx = format_conversation_context(messages, max_turns=4)
    assert "<untrusted_user_input>" not in ctx
    assert "</untrusted_user_input>" not in ctx
    assert "Policy text" not in ctx
    assert "Turn 3 current query" not in ctx
    assert "User: Turn 1 question" in ctx
    assert "Assistant: Turn 1 answer" in ctx
    assert "User: Turn 2 question" in ctx
    assert "Assistant: Turn 2 answer" in ctx

    # Respects max_turns=1 (keeps only the most recent prior turn)
    ctx_one = format_conversation_context(messages, max_turns=1)
    assert "Turn 1" not in ctx_one
    assert "User: Turn 2 question" in ctx_one
    assert "Assistant: Turn 2 answer" in ctx_one

    # Safely truncates long messages
    long_messages = [
        HumanMessage(content="x" * 600),
        AIMessage(content="Short reply"),
        HumanMessage(content="Latest query"),
    ]
    ctx_trunc = format_conversation_context(long_messages, max_chars_per_message=50)
    first_line = ctx_trunc.splitlines()[0]
    assert first_line.startswith("User: ")
    assert first_line.endswith("...")
    assert len(first_line) <= len("User: ") + 50


def test_build_cached_reference_block():
    block = build_cached_reference_block("Cancellations require 30 days written notice.")
    assert block.startswith("<cached_reference>")
    assert block.endswith("</cached_reference>")
    assert "Cancellations require 30 days written notice." in block
    assert "conversation history" in block.lower()
    assert "retrieval tools" in block.lower()
