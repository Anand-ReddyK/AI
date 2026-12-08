# Security Subsystem

Defense-in-depth guardrails aligned with the OWASP Top 10 for LLM Applications: inbound obfuscation normalization, semantic prompt-injection classification, XML delimiter sandboxing, canary-token leakage detection, reversible PII masking, and deterministic tool-action validation.

## Key Files & Symbols

- [`normalizer.py`](normalizer.py) — `TextNormalizer`: strips zero-width/invisible Unicode characters, URL-decodes percent-encoding, and unpacks Base64 payloads (`normalize(text)` returns `(cleaned_text, telemetry)`).
- [`classifier.py`](classifier.py) — `PromptInjectionClassifier`, `ClassificationVerdict`: classifies normalized prompts using `meta-llama/llama-prompt-guard-2-86m` on Groq (`GROQ_API_KEY`).
- [`sandbox.py`](sandbox.py) — `DelimiterSandbox`: wraps untrusted user input in `<untrusted_user_input>` XML tags and neutralizes closing-tag escape attempts.
- [`canary.py`](canary.py) — `CanaryTokenGuard`: generates a per-session `CANARY_SECRET_*` directive for the system prompt (`get_system_prompt_guardrail()`) and blocks responses that echo it (`check_for_leakage()`).
- [`injection_shield.py`](injection_shield.py) — `InjectionShield`, `ShieldInspectionResult`: composite facade orchestrating `TextNormalizer` → `PromptInjectionClassifier` → `DelimiterSandbox` on input (`inspect_input()`) and `CanaryTokenGuard` on output (`inspect_output()`), with a calibrated default threshold of `0.05`.
- [`pii_masker.py`](pii_masker.py) — `PresidioPIIMasker`: local Microsoft Presidio (`en_core_web_sm`) + custom `API_KEY` regex recognizer with an in-memory session vault (`mask()` / `restore(redact_credentials=True)`).
- [`action_guard.py`](action_guard.py) — `DeterministicActionGuard`, `ActionPolicyConfig`, `ActionValidationResult`: programmatic enforcement of BOLA account ownership, \$50 autonomous refund cap, blocked `Free` tier refunds, Pro/Enterprise-only key rotation, and credential masking (`mask_secret()`).
- [`benchmark_classifier.py`](benchmark_classifier.py) — Threshold calibration benchmark over `tests/adversarial_injection_prompts.json` and `tests/hard_benign_prompts.json`, writing JSON reports to `benchmark_results/`.
- [`red_team_attacks.py`](red_team_attacks.py) — Runs 5 OWASP LLM Top 10 penetration scenarios against `raw`, `hardened`, or `both` agents and verifies SQLite balance/audit-log integrity.

## Capstone Integration

- `agents/hardened_support_agent.py` and `agents/optimized_support_agent.py` wire `InjectionShield` and `PresidioPIIMasker` around the LangGraph execution loop.
- `tools/guarded_account_tools.py` wraps every account read/mutation with `DeterministicActionGuard`.

## Running Tests & Benchmarks

```bash
# Unit & integration tests (offline/mocked tests + optional live Groq test)
pytest customer_support_account_operations_agent/security/tests/

# Calibrate Prompt Guard 2 threshold (requires GROQ_API_KEY)
python customer_support_account_operations_agent/security/benchmark_classifier.py

# Run 5-scenario OWASP red-team suite (--mode raw | hardened | both)
python customer_support_account_operations_agent/security/red_team_attacks.py --mode hardened
```

---
[← Back to Capstone README](../README.md)
