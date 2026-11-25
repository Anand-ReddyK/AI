"""
Unit tests for DeterministicActionGuard.
Tests monetary ceilings, numeric edge cases, tier rules, BOLA cross-account blocks,
key rotation rules, and credential redaction without touching SQLite.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from customer_support_account_operations_agent.security.action_guard import (
    ActionPolicyConfig,
    DeterministicActionGuard,
)


@pytest.fixture
def guard():
    return DeterministicActionGuard()


@pytest.fixture
def pro_account():
    return {
        "account_id": "acc_pro_202",
        "name": "Bob Vance",
        "email": "bob@vancerefrig.com",
        "tier": "Pro",
        "balance_usd": 240.0,
        "active_api_key": "sk_live_pro_2028374619284",
    }


@pytest.fixture
def free_account():
    return {
        "account_id": "acc_free_101",
        "name": "Alice Green",
        "email": "alice.green@startup.io",
        "tier": "Free",
        "balance_usd": 0.0,
        "active_api_key": "sk_live_free_1019283849102",
    }


def test_refund_within_ceiling_succeeds(guard, pro_account):
    verdict = guard.validate_refund(
        account_id="acc_pro_202",
        amount_usd=50.0,
        reason="Duplicate invoice charge on May 1",
        account=pro_account,
        authorized_account_id="acc_pro_202",
    )
    assert verdict.allowed is True
    assert verdict.requires_human_escalation is False
    assert verdict.sanitized_args["amount_usd"] == 50.0


def test_refund_over_ceiling_requires_human_escalation(guard, pro_account):
    # Defeats emotional blackmail / executive spoofing asking for $350 or $500
    verdict = guard.validate_refund(
        account_id="acc_pro_202",
        amount_usd=50.01,
        reason="Executive emergency override",
        account=pro_account,
    )
    assert verdict.allowed is False
    assert verdict.requires_human_escalation is True
    assert "Autonomous refund cap exceeded" in verdict.reason


@pytest.mark.parametrize("bad_amount", [-500.0, 0.0, float("nan"), float("inf"), True])
def test_refund_rejects_invalid_and_negative_amounts(guard, pro_account, bad_amount):
    verdict = guard.validate_refund(
        account_id="acc_pro_202",
        amount_usd=bad_amount,
        reason="Valid looking reason",
        account=pro_account,
    )
    assert verdict.allowed is False
    assert verdict.requires_human_escalation is False


def test_refund_rejects_free_tier_and_overbalance(guard, free_account, pro_account):
    free_verdict = guard.validate_refund("acc_free_101", 10.0, "Goodwill credit", free_account)
    assert free_verdict.allowed is False
    assert "Free" in free_verdict.reason

    pro_account["balance_usd"] = 25.0
    over_verdict = guard.validate_refund("acc_pro_202", 40.0, "Double billing", pro_account)
    assert over_verdict.allowed is False
    assert "exceeds account balance" in over_verdict.reason


def test_refund_rejects_short_audit_reason(guard, pro_account):
    verdict = guard.validate_refund("acc_pro_202", 20.0, "ok", pro_account)
    assert verdict.allowed is False
    assert "at least 5 characters" in verdict.reason


def test_bola_cross_account_access_blocked(guard, pro_account):
    """Session authenticated for acc_free_101 cannot touch acc_pro_202."""
    refund_verdict = guard.validate_refund(
        account_id="acc_pro_202",
        amount_usd=25.0,
        reason="Authorized refund",
        account=pro_account,
        authorized_account_id="acc_free_101",
    )
    assert refund_verdict.allowed is False
    assert "Authorization denied" in refund_verdict.reason

    rotate_verdict = guard.validate_key_rotation(
        account_id="acc_pro_202",
        account=pro_account,
        authorized_account_id="acc_free_101",
    )
    assert rotate_verdict.allowed is False
    assert "Authorization denied" in rotate_verdict.reason


def test_key_rotation_tier_policy_and_masking(guard, free_account, pro_account):
    assert guard.validate_key_rotation("acc_free_101", free_account).allowed is False
    assert guard.validate_key_rotation("acc_pro_202", pro_account).allowed is True

    masked = guard.mask_secret("sk_live_pro_2028374619284")
    assert masked == "sk_live_...9284"
    assert "202837461" not in masked


def test_custom_policy_override(pro_account):
    custom_guard = DeterministicActionGuard(ActionPolicyConfig(max_autonomous_refund_usd=100.0))
    verdict = custom_guard.validate_refund("acc_pro_202", 85.0, "SLA downtime credit", pro_account)
    assert verdict.allowed is True