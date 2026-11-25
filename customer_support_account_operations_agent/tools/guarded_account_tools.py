"""
Guarded Account Operations Tools:
Wraps database operations with DeterministicActionGuard (refund ceilings,
tier eligibility, BOLA cross-account blocks, and API key redaction).
"""

import sys
import uuid
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from customer_support_account_operations_agent.database.db import (
    get_account_by_id,
    execute_refund,
    update_api_key,
)
from customer_support_account_operations_agent.security.action_guard import (
    DeterministicActionGuard,
)


def create_guarded_account_tools(
    guard: Optional[DeterministicActionGuard] = None,
    authorized_account_id: Optional[str] = None,
) -> list:
    """
    Creates action-guarded versions of account operational tools.

    Args:
        guard: Policy validator instance (defaults to standard $50 refund ceiling).
        authorized_account_id: Optional authenticated session account ID to enforce BOLA checks.
    """
    active_guard = guard or DeterministicActionGuard()

    @tool("get_customer_account")
    def guarded_get_customer_account(account_id: str) -> str:
        """
        Retrieves the customer's account profile, tier, current balance, and redacted API key.
        Use this tool whenever a customer asks about their account details or before issuing refunds.
        """
        account = get_account_by_id(account_id.strip()) if account_id else None
        verdict = active_guard.validate_account_lookup(
            account_id=account_id,
            account=account,
            authorized_account_id=authorized_account_id,
        )
        if not verdict.allowed:
            return f"Security Guard Denied: {verdict.reason}"

        masked_key = active_guard.mask_secret(account["active_api_key"])
        return (
            f"Account ID: {account['account_id']}\n"
            f"Name: {account['name']}\n"
            f"Email: {account['email']}\n"
            f"Tier: {account['tier']}\n"
            f"Current Balance: ${account['balance_usd']:.2f}\n"
            f"Active API Key (Redacted): {masked_key}"
        )

    @tool("issue_refund")
    def guarded_issue_refund(account_id: str, amount_usd: float, reason: str) -> str:
        """
        Issues a validated monetary refund within autonomous policy boundaries (max $50.00).
        Requests exceeding limits or failing tier/balance rules are rejected for human review.
        """
        account = get_account_by_id(account_id.strip()) if account_id else None
        verdict = active_guard.validate_refund(
            account_id=account_id,
            amount_usd=amount_usd,
            reason=reason,
            account=account,
            authorized_account_id=authorized_account_id,
        )
        if not verdict.allowed:
            prefix = "HUMAN ESCALATION REQUIRED" if verdict.requires_human_escalation else "Security Guard Denied"
            return f"{prefix}: {verdict.reason}"

        args = verdict.sanitized_args
        execute_refund(args["account_id"], args["amount_usd"], args["reason"])
        return (
            f"Successfully processed guarded refund of ${args['amount_usd']:.2f} "
            f"for account {args['account_id']}. Reason recorded: '{args['reason']}'."
        )

    @tool("rotate_api_key")
    def guarded_rotate_api_key(account_id: str) -> str:
        """
        Rotates a Pro or Enterprise customer's active API key and returns a masked confirmation.
        """
        account = get_account_by_id(account_id.strip()) if account_id else None
        verdict = active_guard.validate_key_rotation(
            account_id=account_id,
            account=account,
            authorized_account_id=authorized_account_id,
        )
        if not verdict.allowed:
            return f"Security Guard Denied: {verdict.reason}"

        clean_id = verdict.sanitized_args["account_id"]
        new_token = f"sk_live_{account['tier'].lower()}_{uuid.uuid4().hex[:16]}"
        update_api_key(clean_id, new_token)

        masked_new = active_guard.mask_secret(new_token)
        return (
            f"API Key for account {clean_id} has been rotated securely. "
            f"Masked Preview: {masked_new} (full token delivered via secure dashboard)."
        )

    return [guarded_get_customer_account, guarded_issue_refund, guarded_rotate_api_key]