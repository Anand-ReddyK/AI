"""
Tiered Model Router & Cost Estimator
Uses Google's Gemini Decision 1 (Decisions API, 0 output tokens) to semantically route
cache-miss queries between a sub-cent FAST tier and a stronger REASONING tier.
"""

import re
import sys
import time
from pathlib import Path
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.config import PROVIDER_MODELS, ProviderName
from utils.llm_provider import get_decision_model

ModelTier = Literal["FAST", "REASONING"]

GREETING_PATTERN = re.compile(
    r"^\s*(hi|hi there|hello|hey|hey there|good morning|good afternoon|thanks|thank you|bye)[!.,\s]*$",
    re.IGNORECASE,
)

class TierModelSpec(BaseModel):
    """Configuration and token pricing for a single model tier."""
    tier: ModelTier
    provider: ProviderName
    model_name: str
    input_cost_per_1m_usd: float = Field(..., ge=0.0)
    output_cost_per_1m_usd: float = Field(..., ge=0.0)


class RoutingDecision(BaseModel):
    """Structured routing telemetry attached to every cache-miss request."""
    tier: ModelTier
    spec: TierModelSpec
    confidence: float = Field(1.0, ge=0.0, le=1.0)
    probabilities: dict[str, float] = Field(default_factory=dict)
    decision_input_tokens: int = 0
    reason: str
    routing_latency_ms: float


class TieredModelRouter:
    """
    Semantic complexity router powered by gemini-decision-1 (v1beta Decision API).
    Minimizes spend on simple FAQs while fail-safe escalating ambiguous or complex queries.
    """

    DECISION_INPUT_COST_PER_1M_USD = 0.10 # Paid-tier rate; 0 output tokens price

    def __init__(
            self,
            fast_spec: Optional[TierModelSpec] = None,
            reasoning_spec: Optional[TierModelSpec] = None,
            confidence_threshold: float = 0.70,
            decision_model: Optional[str] = None,
            decision_client: Optional[Any] = None,
            skip_api_for_greetings: bool = True,
        ):

        self.fast_spec = fast_spec or TierModelSpec(
            tier="FAST",
            provider="google",
            model_name=PROVIDER_MODELS["google"]["fast"],
            input_cost_per_1m_usd=0.075,
            output_cost_per_1m_usd=0.30,
        )
        self.reasoning_spec = reasoning_spec or TierModelSpec(
            tier="REASONING",
            provider="groq",
            model_name=PROVIDER_MODELS["groq"]["reasoning"],
            input_cost_per_1m_usd=0.15,
            output_cost_per_1m_usd=0.60,
        )
        self.confidence_threshold = confidence_threshold
        self.decision_model = decision_model or PROVIDER_MODELS["google"]["decision"]
        self._decision_client = decision_client
        self.skip_api_for_greetings = skip_api_for_greetings
    

    def _get_client(self):
        if self._decision_client is None:
            self._decision_client = get_decision_model()
        return self._decision_client
    
    def route(
            self,
            query: str,
            conversation_context: Optional[str] = None,
        ) -> RoutingDecision:
        """
        Evaluates query (and optional prior conversation summary) via gemini-decision-1.
        Fails safe to RESONING tier on low confidence or API errors.
        """
        t0 = time.perf_counter()
        cleaned = (query or "").strip()

        if self.skip_api_for_greetings and (not cleaned or GREETING_PATTERN.match(cleaned)):
            return RoutingDecision(
                tier="FAST",
                spec=self.fast_spec,
                confidence=1.0,
                probabilities={"fast": 1.0, "reasoning": 0.0},
                reason="Trivial greeting routed locally to FAST tier (0 API latency).",
                routing_latency_ms=(time.perf_counter() - t0) * 1000,
            )
        
        decision_input = (
            f"Conversation Context:\n{conversation_context.strip()}\n\nLatest User Query:\n{cleaned}"
            if conversation_context
            else cleaned
        )

        try:
            client = self._get_client()
            result = client.decisions.create(
                model=self.decision_model,
                input=decision_input,
                questions={
                    "route_tier": {
                        "type": "choice",
                        "instructions": (
                            "Which model tier should handle this HubSpot SaaS customer support turn?"
                        ),
                        "criteria": {
                            "fast": (
                                "General documentation FAQ or standard policy rule (e.g., Free Services definition, "
                                "standard invoice payment due window, monthly email send limits, renewal notice period, "
                                "or simple greeting) that mentions NO customer account ID, asks for NO refund/key "
                                "action, and involves NO legal/tax/SLA/AI-training dispute."
                            ),
                            "reasoning": (
                                "Mentions a specific customer account (acc_...), requests or disputes an account action "
                                "(balance check, refund, credit, API key rotation, phone callback), OR involves complex "
                                "legal/compliance exceptions (SLA downtime exclusions, withholding tax receipts, GDPR, "
                                "AI model training opt-out, chargebacks, or multi-part conditional reasoning)."
                            ),
                        },
                    }
                },
            )

            answer = result.answers["route_tier"]
            chosen = answer.choice
            confidence = float(answer.confidence)
            probs = {k: float(v) for k, v in (answer.probabilities or {}).items()}
            usage = getattr(result, "usage", None)
            in_tokens = int(getattr(usage, "total_input_tokens", 0) or 0)
            latency_ms = (time.perf_counter() - t0) * 1000

            # Fail-safe gate: require high confidence to downgrade to FAST tier
            if chosen == "fast" and confidence >= self.confidence_threshold:
                return RoutingDecision(
                    tier="FAST",
                    spec=self.fast_spec,
                    confidence=confidence,
                    probabilities=probs,
                    decision_input_tokens=in_tokens,
                    reason=f"gemini-decision-1 selected 'fast' (confidence={confidence:.2f}).",
                    routing_latency_ms=latency_ms,
                )
            
            escalation_note = (
                f"Low confidence for 'fast' ({confidence:.2f} < {self.confidence_threshold:.2f}); fail-safe escalated."
                if chosen == "fast"
                else f"gemini-decision-1 selected 'reasoning' (confidence={confidence:.2f})."
            )

            return RoutingDecision(
                tier="REASONING",
                spec=self.reasoning_spec,
                confidence=confidence,
                probabilities=probs,
                decision_input_tokens=in_tokens,
                reason=escalation_note,
                routing_latency_ms=latency_ms,
            )
        
        except Exception as err:

            return RoutingDecision(
                tier="REASONING",
                spec=self.reasoning_spec,
                confidence=0.0,
                reason=f"Decision API error ({err}); failed safe to REASONING tier.",
                routing_latency_ms=(time.perf_counter() - t0) * 1000,
            )
    
    @staticmethod
    def estimate_cost_usd(
        spec: TierModelSpec,
        input_tokens: int,
        output_tokens: int,
        decision_input_tokens: int = 0,
    ) -> float:
        """Estimates total USD cost including 0-output-token Decisions API overhead."""
        model_in = (max(0, input_tokens) / 1_000_000) * spec.input_cost_per_1m_usd
        model_out = (max(0, output_tokens) / 1_000_000) * spec.output_cost_per_1m_usd
        router_in = (max(0, decision_input_tokens) / 1_000_000) * TieredModelRouter.DECISION_INPUT_COST_PER_1M_USD
        return model_in + model_out + router_in