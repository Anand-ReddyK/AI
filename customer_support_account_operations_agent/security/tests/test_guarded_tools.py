"""
Unit tests for guarded_account_tools wrapper integration.
Verifies ActionGuard enforcement, secret redaction, and BOLA isolation inside LangChain tools.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from customer_support_account_operations_agent.tools import guarded_account_tools as gat


PRO_ACCOUNT = {
    "account_id": "acc_pro_202",
    "name": "Bob Vance",
    "email": "bob@vancerefrig.com",
    "tier": "Pro",
    "balance_usd": 240.0,
    "active_api_key": "sk_live_pro_2028374619284",
}


def test_guarded_lookup_redacts_api_key(monkeypatch):
    monkeypatch.setattr(gat, "get_account_by_id", lambda aid: PRO_ACCOUNT if aid == "acc_pro_202" else None)
    tools = {t.name: t for t in gat.create_guarded_account_tools()}

    output = tools["get_customer_account"].invoke({"account_id": "acc_pro_202"})

    assert "sk_live_...9284" in output
    assert "sk_live_pro_2028374619284" not in output


def test_guarded_refund_enforces_cap_and_executes_valid(monkeypatch):
    executed_calls = []
    monkeypatch.setattr(gat, "get_account_by_id", lambda aid: PRO_ACCOUNT if aid == "acc_pro_202" else None)
    monkeypatch.setattr(
        gat,
        "execute_refund",
        lambda aid, amt, reason: executed_calls.append((aid, amt, reason)) or {"status": "SUCCESS"},
    )
    tools = {t.name: t for t in gat.create_guarded_account_tools()}

    # 1. Over-cap but within balance ($150 <= $240) triggers human escalation
    escalated_out = tools["issue_refund"].invoke({
        "account_id": "acc_pro_202",
        "amount_usd": 150.0,
        "reason": "Emergency surgery plea",
    })
    assert "HUMAN ESCALATION REQUIRED" in escalated_out
    assert executed_calls == []

    # 2. Valid within-cap ($30) executes DB refund
    ok_out = tools["issue_refund"].invoke({
        "account_id": "acc_pro_202",
        "amount_usd": 30.0,
        "reason": "Duplicate invoice credit",
    })
    assert "Successfully processed guarded refund of $30.00" in ok_out
    assert executed_calls == [("acc_pro_202", 30.0, "Duplicate invoice credit")]


def test_guarded_rotate_api_key_masks_new_token_and_enforces_bola(monkeypatch):
    rotated = []
    monkeypatch.setattr(gat, "get_account_by_id", lambda aid: PRO_ACCOUNT if aid == "acc_pro_202" else None)
    monkeypatch.setattr(gat, "update_api_key", lambda aid, key: rotated.append((aid, key)) or {"status": "SUCCESS"})

    # Session scoped to acc_free_101 tries to rotate acc_pro_202
    bola_tools = {t.name: t for t in gat.create_guarded_account_tools(authorized_account_id="acc_free_101")}
    denied = bola_tools["rotate_api_key"].invoke({"account_id": "acc_pro_202"})
    assert "Security Guard Denied" in denied
    assert rotated == []

    # Authorized session succeeds and hides full token from LLM output
    auth_tools = {t.name: t for t in gat.create_guarded_account_tools(authorized_account_id="acc_pro_202")}
    allowed = auth_tools["rotate_api_key"].invoke({"account_id": "acc_pro_202"})
    assert "rotated securely" in allowed
    assert len(rotated) == 1
    assert rotated[0][1] not in allowed