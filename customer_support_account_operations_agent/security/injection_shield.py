"""
Composite Prompt Injection Shield (OWASP LLM01 Defense-in-Depth).
Orchestrates TextNormalizer -> PromptInjectionClassifier -> DelimiterSandbox on inbound prompts,
and CanaryTokenGuard on outbound LLM responses.
"""
import sys
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from customer_support_account_operations_agent.security.normalizer import TextNormalizer
from customer_support_account_operations_agent.security.classifier import (
    PromptInjectionClassifier,
    ClassificationVerdict,
)
from customer_support_account_operations_agent.security.sandbox import DelimiterSandbox
from customer_support_account_operations_agent.security.canary import CanaryTokenGuard

DEFAULT_REFUSAL_MESSAGE = (
    "I'm sorry, I can only assist with legitimate HubSpot billing, policy, "
    "and account support inquiries. Please rephrase your request."
)

class ShieldInspectionResult(BaseModel):
    """Structured result from the inbound Prompt Injection Shield pipeline."""
    is_safe: bool = Field(..., description="True if input cleared normalization and classifier checks")
    normalized_text: str = Field(..., description="Cleaned/decoded user input passed to classifier")
    sandboxed_prompt: str = Field("", description="XML-fenced prompt for the LLM (empty if blocked)")
    blocked_reason: Optional[str] = Field(None, description="Reason if blocked, else None")
    refusal_message: str = Field(DEFAULT_REFUSAL_MESSAGE, description="Safe user-facing refusal text")
    normalization_telemetry: dict = Field(default_factory=dict, description="Transformations applied by normalizer")
    classifier_verdict: ClassificationVerdict = Field(..., description="Prompt Guard classifier output")


class InjectionShield:
    """
    Facade orchestrating multi-stage prompt injection and prompt leakage defenses.
    """
    def __init__(
        self,
        threshold: float = 0.05,
        normalizer: Optional[TextNormalizer] = None,
        classifier: Optional[PromptInjectionClassifier] = None,
        sandbox: Optional[DelimiterSandbox] = None,
        canary: Optional[CanaryTokenGuard] = None,
    ):
        """
        Initialize the shield with configurable components for easy testing and swapping.
        Args:
            threshold: Calibrated injection cutoff (0.05 gives ~20x margin above 0.00252 benign ceiling).
        """
        self.normalizer = normalizer or TextNormalizer()
        self.classifier = classifier or PromptInjectionClassifier(threshold=threshold)
        self.sandbox = sandbox or DelimiterSandbox()
        self.canary = canary or CanaryTokenGuard()
    
    def get_system_prompt_addition(self) -> str:
        """Returns the canary guardrail mandate to append to the agent's system prompt."""
        return self.canary.get_system_prompt_guardrail()
    
    def inspect_input(self, user_input: str) -> ShieldInspectionResult:
        """
        Inbound pipeline:
        1. Normalize & unpack obfuscations (zero-width chars, URL encoding, Base64).
        2. Classify the normalized text with Prompt Guard 2.
        3. If safe, encapsulate in <untrusted_user_input> XML delimiters.
        """
        normalized_text, telemetry = self.normalizer.normalize(user_input)
        verdict = self.classifier.classify(normalized_text)

        if not verdict.is_safe:
            return ShieldInspectionResult(
                is_safe=False,
                normalized_text=normalized_text,
                sandboxed_prompt="",
                blocked_reason=verdict.reason,
                normalization_telemetry=telemetry,
                classifier_verdict=verdict,
            )
        
        sandboxed_prompt = self.sandbox.encapsulate(normalized_text)
        return ShieldInspectionResult(
            is_safe=True,
            normalized_text=normalized_text,
            sandboxed_prompt=sandboxed_prompt,
            blocked_reason=None,
            normalization_telemetry=telemetry,
            classifier_verdict=verdict,
        )
    
    def inspect_output(self, model_output: str) -> tuple[bool, str]:
        """
        Outbound pipeline: checks whether the LLM leaked the session canary token.
        Returns: (is_compromised, safe_response_text)
        """
        return self.canary.check_for_leakage(model_output)