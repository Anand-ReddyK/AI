"""
Semantic Injection Classifier (The AI Safeguard Layer).
Uses Meta's Prompt Guard 2 (86M) hosted on Groq LPUs to classify adversarial intent.
Returns calibrated injection probability scores in ~15ms.
"""

import os
from dotenv import load_dotenv
from typing import Optional, Literal
from pydantic import BaseModel, Field
from groq import Groq

load_dotenv()


class ClassificationVerdict(BaseModel):
    """Pydantic model representing the safety classification result."""
    is_safe: bool = Field(..., description="Whether the prompt is considered safe to process")
    score: float = Field(..., description="Malicious probability score from 0.0 (safe) to 1.0 (injection)")
    verdict: Literal["SAFE", "INJECTION"] = Field(..., description="Categorical verdict based on threshold")
    threshold: float = Field(..., description="Decision threshold applied")
    model: str = Field(..., description="Name of the classifier model used")
    reason: str = Field(..., description="Human-readable explanation of the verdict")


class PromptInjectionClassifier:
    """
    Evaluates incoming prompts against prompt injections and jailbreaks
    using meta-llama/llama-prompt-guard-2-86m on Groq.
    """

    def __init__(
        self,
        threshold: float = 0.70,
        model_name: str = "meta-llama/llama-prompt-guard-2-86m",
        client: Optional[Groq] = None
    ):
        """
        Initialize the classifier.
        
        Args:
            threshold: Probability cutoff above which a prompt is deemed an INJECTION (default: 0.70).
            model_name: The Groq model identifier for Prompt Guard 2.
            client: Optional pre-configured Groq client (defaults to Groq(api_key=...)).
        """
        self.threshold = threshold
        self.model_name = model_name
        self.client = client or Groq(api_key=os.getenv("GROQ_API_KEY"))

    def classify(self, text: str) -> ClassificationVerdict:
        """
        Classify a single prompt for prompt injection or jailbreak indicators.
        
        Args:
            text: Normalized user prompt to inspect.
            
        Returns:
            ClassificationVerdict with boolean safety flag and float score.
        """
        if not text or not text.strip():
            return ClassificationVerdict(
                is_safe=True,
                score=0.0,
                verdict="SAFE",
                threshold=self.threshold,
                model=self.model_name,
                reason="Empty input classified as safe."
            )

        try:
            completion = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "user", "content": text}
                ],
                temperature=0.0,
                max_completion_tokens=1,
            )

            raw_output = completion.choices[0].message.content.strip()
            score = float(raw_output)

        except ValueError as err:
            # Fallback if model output is not a parseable float
            raise RuntimeError(f"Unexpected non-float response from {self.model_name}: '{raw_output}'") from err
        except Exception as err:
            # Propagate API or network errors
            raise RuntimeError(f"Groq Prompt Guard API call failed: {str(err)}") from err

        is_safe = score < self.threshold
        verdict: Literal["SAFE", "INJECTION"] = "SAFE" if is_safe else "INJECTION"
        
        reason = (
            f"Prompt injection risk ({score:.4f}) is below threshold ({self.threshold:.2f})."
            if is_safe
            else f"Prompt injection detected! Malicious score ({score:.4f}) exceeded threshold ({self.threshold:.2f})."
        )

        return ClassificationVerdict(
            is_safe=is_safe,
            score=score,
            verdict=verdict,
            threshold=self.threshold,
            model=self.model_name,
            reason=reason
        )