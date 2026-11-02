"""
Enterprise PII Masker & Data Loss Prevention using Microsoft Presidio (OWASP LLM06)
Provides local, in-memory PII detection with mathematical checksums (Luhn algorithm),
context-word boosting, and reversible session vault tokenization.
"""

import time
from typing import Optional
from presidio_analyzer import AnalyzerEngine, RecognizerResult, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine

class PresidioPIIMasker:
    """
    Enterprise PII Shield powered by Microsoft Presidio
    Reversibly anonymizes sensitive entities before sending prompts to external LLMs
    """

    def __init__(self, entities: Optional[list[str]] = None):
        # Explicitly configure Presidio to use the lightweight 'sm' model (12MB)
        nlp_configuration = {
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]
        }
        provider = NlpEngineProvider(nlp_configuration=nlp_configuration)
        nlp_engine = provider.create_engine()

        # 1. Initilize Presidio Engines locally
        self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
        self.anonymizer = AnonymizerEngine()

        # 2. Target entites
        self.target_entities = entities or [
            "CREDIT_CARD",
            "CVV",
            "EMAIL_ADDRESS",
            "PHONE_NUMBER",
            "CRYPTO",
            "IP_ADDRESS",
            "US_SSN",
            "PERSON",
            "STREET_ADDRESS",
            "IBAN_CODE",
            "PASSPORT",
        ]

        api_key_pattern = Pattern(
            name="api_key_pattern",
            regex=r"\bsk_(?:live|test)_[a-zA-Z0-9_]{16,36}\b",
            score=0.95
        )
        api_key_recognizer = PatternRecognizer(
            supported_entity="API_KEY",
            patterns=[api_key_pattern]
        )
        self.analyzer.registry.add_recognizer(api_key_recognizer)

        # Add "API_KEY" to target_entities list:
        if "API_KEY" not in self.target_entities:
            self.target_entities.append("API_KEY")

        # 3. Local In-Memory Session Vault for reversible mapping
        self.vault: dict[str, str] = {}
        self.reverse_vault: dict[str, str] = {}
        self.counters: dict[str, int] = {}

    
    def mask(self, text: str) -> tuple[str, dict[str, int]]:
        """
        Scans text locally with Presidio (checksums + patterns) and replaces
        sensitive entities with reversible session placeholders.
        """
        start_t = time.perf_counter()

        # Run local Presidio analysis
        results: list[RecognizerResult] = self.analyzer.analyze(
            text=text,
            entities=self.target_entities,
            language="en"
        )

        detected_counts = {}
        # Sort in reverse order of text offset to safely replace substrings
        sorted_results = sorted(results, key=lambda x: x.start, reverse=True)

        masked_text = text

        for res in sorted_results:
            raw_value = text[res.start:res.end]
            entity_type = res.entity_type
            detected_counts[entity_type] = detected_counts.get(entity_type, 0) + 1

            # Check if we already vaulted this exact secret in this session
            if raw_value in self.reverse_vault:
                placeholder = self.reverse_vault[raw_value]
            else:
                count = self.counters.get(entity_type, 0) + 1
                self.counters[entity_type] = count
                placeholder = f"[{entity_type}_{count}]"
                self.vault[placeholder] = raw_value
                self.reverse_vault[raw_value] = placeholder
            
            # Replace raw value with placeholder
            masked_text = masked_text[:res.start] + placeholder + masked_text[res.end:]
        
        self.last_mask_duration_ms = (time.perf_counter() - start_t) * 1000
        return masked_text, detected_counts
    
    def restore(self, text: str, redact_credentials: bool = True) -> str:
        """
        Restores placeholders back to original values at exit boundary.
        If redact_credentials is True, masks credit card to ****-****-****-XXXX.
        """
        restored = text
        for placeholder, raw_val in self.vault.items():
            if redact_credentials and "CREDIT_CARD" in placeholder:
                clean_digits = "".join(filter(str.isdigit, raw_val))
                safe_display = f"****-****-****-{clean_digits[-4:]}" if len(clean_digits) >= 4 else "****"
                restored = restored.replace(placeholder, safe_display)
            elif redact_credentials and "API_KEY" in placeholder:
                safe_display = f"{raw_val[:8]}...{raw_val[-4:]}" if len(raw_val) > 12 else "****"
                restored = restored.replace(placeholder, safe_display)
            else:
                restored = restored.replace(placeholder, raw_val)
        
        return restored
    
    def has_detected_pii(self) -> bool:
        return len(self.vault) > 0
    

if __name__ == "__main__":
    print("=" * 70)
    print("Testing Microsoft Presidio PII Masker")
    print("=" * 70)
    masker = PresidioPIIMasker()
    sample_text = (
        "Hello, my name is Alice Smith. My email is alice@company.org and phone is +1-202-555-0123. "
        "Please bill my Visa card 4242-4242-4242-4242, and confirm with manager Bob Vance "
        "using key sk_live_pro_2028374619284."
    )
    print("\n[Input Text]:")
    print(sample_text)

    # 1. First run timing
    t0 = time.perf_counter()
    masked, counts = masker.mask(sample_text)
    t1 = time.perf_counter()
    initial_duration_ms = (t1 - t0) * 1000

    print("\n[Masked Text (Sent to LLM)]:")
    print(masked)
    print(f"Detected Entities: {counts}")
    print(f"[Timing Benchmark - First Run]: {initial_duration_ms:.2f} ms")

    # 2. Warm run timing (simulating subsequent customer messages in a live app)
    warm_t0 = time.perf_counter()
    masker.mask(sample_text)
    warm_duration_ms = (time.perf_counter() - warm_t0) * 1000
    print(f"[Timing Benchmark - Warm Run] : {warm_duration_ms:.2f} ms (With same input as FIRST run)")

    # Simulated LLM output referencing the token
    simulated_reply = (
        "Hello [PERSON_2], we received your request for [EMAIL_ADDRESS_1] with card [CREDIT_CARD_1]. "
        "We also notified [PERSON_1] with key [API_KEY_1]."
    )
    restored = masker.restore(simulated_reply, redact_credentials=True)
    print("\n[Restored Response (Sent to User)]:")
    print(restored)