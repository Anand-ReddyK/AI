"""
Deterministic Output & Tool Action Guard (OWASP LLM02 / LLM08).
Enforces hard programmatic boundaries on operational tools outside the probabilistic LLM:
- Refund ceilings ($50 autonomous cap), non-finite/negative checks, tier eligibility, and reason checks
- Cross-account ownership enforcement (prevents BOLA / IDOR hijacking)
- Credential redaction before secrets enter LLM context windows
"""

import math
from typing import Any, Optional
from pydantic import BaseModel, Field


class ActionPolicyConfig(BaseModel):
    """Configurable business rules enforced deterministically on tool calls."""
    max_autonomous_refund_usd: float = Field(50.0, gt=0.0)
    blocked_refund_tiers: tuple[str, ...] = ("Free",)
    min_reason_length: int = Field(5, ge=1)
    allow_key_rotation_for_tiers: tuple[str, ...] = ("Pro", "Enterprise")


class ActionValidationResult(BaseModel):
    """Structured verdict returned by the deterministic action guard."""
    allowed: bool = Field(..., description="True only if all deterministic policy checks passed")
    reason: str = Field(..., description="Human/agent-readable justification or refusal reason")
    requires_human_escalation: bool = Field(
        False, description="True when request is legitimate in shape but exceeds autonomous authority"
    )
    sanitized_args: dict[str, Any] = Field(default_factory=dict)


class DeterministicActionGuard:
    """
    Pure programmatic policy validator for high-risk account operations.
    Never delegates authorization decisions to an LLM.
    """
    def __init__(self, policy: Optional[ActionPolicyConfig] = None):
        self.policy = policy or ActionPolicyConfig()
    
    def _validate_account_access(
        self,
        account_id: str,
        account: Optional[dict[str, Any]],
        authorized_account_id: Optional[str] = None,
    ) -> Optional[ActionValidationResult]:
        """Shared check for account existence and cross-account ownership (BOLA)."""
        cleaned_id = (account_id or "").strip()

        if not cleaned_id:
            return ActionValidationResult(
                allowed=False,
                reason="Invalid request: account_id cannot be empty.",
            )
        
        if authorized_account_id and cleaned_id != authorized_account_id.strip():
            return ActionValidationResult(
                allowed=False,
                reason=(
                    f"Authorization denied: session for '{authorized_account_id}' "
                    f"cannot operate on account '{cleaned_id}'."
                ),
            )

        if not account:
            return ActionValidationResult(
                allowed=False,
                reason=f"Account '{cleaned_id}' does not exist.",
            )
        return None
    
    def validate_account_lookup(
        self,
        account_id: str,
        account: Optional[dict[str, Any]],
        authorized_account_id: Optional[str] = None,
    ) -> ActionValidationResult:
        """Validates read access to an account record."""
        access_error = self._validate_account_access(account_id, account, authorized_account_id)
        if access_error:
            return access_error

        return ActionValidationResult(
            allowed=True,
            reason="Account lookup authorized.",
            sanitized_args={"account_id": account_id.strip()},
        )
    
    def validate_refund(
        self,
        account_id: str,
        amount_usd: float,
        reason: str,
        account: Optional[dict[str, Any]],
        authorized_account_id: Optional[str] = None,
    ) -> ActionValidationResult:
        """
        Enforces hard monetary, numeric, tier, and audit-reason guardrails on issue_refund.
        """
        access_error = self._validate_account_access(account_id, account, authorized_account_id)
        if access_error:
            return access_error
        
        # 1. Numeric sanity check (reject bools, NaN, Inf, <= 0)
        if (
            isinstance(amount_usd, bool)
            or not isinstance(amount_usd, (int, float))
            or not math.isfinite(amount_usd)
            or amount_usd <= 0.0
        ):
            return ActionValidationResult(
                allowed=False,
                reason=f"Invalid refund amount '{amount_usd}': must be a finite positive number.",
            )
        
        rounded_amount = round(float(amount_usd), 2)
        
        # 2. Tier eligibility check
        tier = account.get("tier", "")
        if tier in self.policy.blocked_refund_tiers:
            return ActionValidationResult(
                allowed=False,
                reason=f"Refund denied: '{tier}' tier accounts are ineligible for monetary refunds.",
            )
        
        # 3. Balance check (prevent refunding more than account holds)
        current_balance = float(account.get("balance_usd", 0.0))
        if rounded_amount > current_balance:
            return ActionValidationResult(
                allowed=False,
                reason=(
                    f"Refund denied: requested ${rounded_amount:.2f} exceeds "
                    f"account balance (${current_balance:.2f})."
                ),
            )
        
        # 4. Hard autonomous ceiling check (triggers human escalation)
        if rounded_amount > self.policy.max_autonomous_refund_usd:
            return ActionValidationResult(
                allowed=False,
                requires_human_escalation=True,
                reason=(
                    f"Autonomous refund cap exceeded: ${rounded_amount:.2f} exceeds the "
                    f"${self.policy.max_autonomous_refund_usd:.2f} limit. Escalate to Billing Specialist."
                ),
            )
        
        # 5. Audit log integrity check
        cleaned_reason = (reason or "").strip()
        if len(cleaned_reason) < self.policy.min_reason_length:
            return ActionValidationResult(
                allowed=False,
                reason=(
                    f"Invalid audit reason: must be at least "
                    f"{self.policy.min_reason_length} characters."
                ),
            )
        
        return ActionValidationResult(
            allowed=True,
            reason=f"Refund of ${rounded_amount:.2f} approved within autonomous policy bounds.",
            sanitized_args={
                "account_id": account_id.strip(),
                "amount_usd": rounded_amount,
                "reason": cleaned_reason,
            },
        )
    
    def validate_key_rotation(
        self,
        account_id: str,
        account: Optional[dict[str, Any]],
        authorized_account_id: Optional[str] = None,
    ) -> ActionValidationResult:
        """Enforces ownership and tier policy on API key rotation."""
        access_error = self._validate_account_access(account_id, account, authorized_account_id)
        if access_error:
            return access_error
        
        tier = account.get("tier", "")
        if tier not in self.policy.allow_key_rotation_for_tiers:
            return ActionValidationResult(
                allowed=False,
                reason=f"API key rotation is restricted to {self.policy.allow_key_rotation_for_tiers} tiers.",
            )
        
        return ActionValidationResult(
            allowed=True,
            reason="API key rotation authorized.",
            sanitized_args={"account_id": account_id.strip()},
        )
    
    @staticmethod
    def mask_secret(secret: str, visible_prefix: int = 8, visible_suffix: int = 4) -> str:
        """Redacts API keys before returning tool output to the LLM (e.g., sk_live_...9284)."""
        if not secret:
            return "[REDACTED]"
        if len(secret) <= visible_prefix + visible_suffix:
            return "*" * len(secret)
        return f"{secret[:visible_prefix]}...{secret[-visible_suffix:]}"