"""
SSE Streaming Utilities & Token-Level Security Sanitizer (Milestone 8.2).

Provides:
- `format_sse`: Formats standard Server-Sent Events frames.
- `extract_reasoning_and_text_from_chunk`: Extracts `(reasoning_text, answer_text)`
  uniformly across Groq (`reasoning_content`) and Gemini/Anthropic (`thinking` blocks).
- `TokenStreamSanitizer`: Streaming lookahead buffer that prevents split PII
  placeholders (`[PER` + `SON_1]`) or split canary prefixes (`CANARY_` + `SECRET_...`)
  from leaking raw mid-stream, while restoring non-credential PII and redacting
  credit cards and API keys.
"""

import json
from typing import Any, Optional

CANARY_PREFIX = "CANARY_SECRET_"
_MAX_BRACKET_LOOKAHEAD = 32


def format_sse(event: str, data: dict[str, Any]) -> str:
    """Formats a Server-Sent Event frame with JSON payload."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def extract_reasoning_and_text_from_chunk(chunk: Any) -> tuple[str, str]:
    """Extracts `(reasoning_text, answer_text)` from a LangChain message or chunk.

    Supports:
    - Groq `additional_kwargs.get("reasoning_content")` + string `content`
    - Gemini/Anthropic list-of-blocks `content` with `type == "thinking"` vs `type == "text"`
    - Empty or tool-call-only chunks without raising.
    """
    if chunk is None:
        return "", ""

    reasoning_parts: list[str] = []
    answer_parts: list[str] = []

    additional_kwargs = getattr(chunk, "additional_kwargs", None)
    if isinstance(additional_kwargs, dict):
        reasoning_kw = additional_kwargs.get("reasoning_content")
        if isinstance(reasoning_kw, str) and reasoning_kw:
            reasoning_parts.append(reasoning_kw)

    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        if content:
            answer_parts.append(content)
    elif isinstance(content, list):
        for item in content:
            if isinstance(item, dict):
                block_type = item.get("type")
                if block_type == "thinking":
                    val = item.get("thinking") or item.get("text") or ""
                    if isinstance(val, str) and val:
                        reasoning_parts.append(val)
                elif block_type == "text":
                    val = item.get("text") or ""
                    if isinstance(val, str) and val:
                        answer_parts.append(val)
            elif isinstance(item, str) and item:
                answer_parts.append(item)

    return "".join(reasoning_parts), "".join(answer_parts)


class TokenStreamSanitizer:
    """Lookahead stream sanitizer for PII restoration and canary leak suppression."""

    def __init__(
        self,
        pii_vault: Optional[dict[str, str]] = None,
        canary_token: Optional[str] = None,
    ) -> None:
        self.pii_vault: dict[str, str] = dict(pii_vault or {})
        self.canary_token: Optional[str] = canary_token
        self.canary_triggered: bool = False
        self._buffer: str = ""

    def update_vault(self, pii_vault: Optional[dict[str, str]]) -> None:
        """Updates the active PII vault (e.g. after a stateful tool call)."""
        if pii_vault is not None:
            self.pii_vault = dict(pii_vault)

    def _contains_canary(self, text: str) -> bool:
        if CANARY_PREFIX in text:
            return True
        if self.canary_token and self.canary_token in text:
            return True
        return False

    def _restore_placeholders(self, text: str) -> str:
        """Restores vaulted PII placeholders while redacting credit cards and API keys."""
        restored = text
        for placeholder, raw_val in self.pii_vault.items():
            if placeholder not in restored:
                continue
            if "CREDIT_CARD" in placeholder:
                clean_digits = "".join(filter(str.isdigit, raw_val))
                safe_display = (
                    f"****-****-****-{clean_digits[-4:]}"
                    if len(clean_digits) >= 4
                    else "****"
                )
                restored = restored.replace(placeholder, safe_display)
            elif "API_KEY" in placeholder:
                safe_display = (
                    f"{raw_val[:8]}...{raw_val[-4:]}"
                    if len(raw_val) > 12
                    else "****"
                )
                restored = restored.replace(placeholder, safe_display)
            else:
                restored = restored.replace(placeholder, raw_val)
        return restored

    def _compute_hold_index(self, text: str) -> int:
        """Returns the index from which trailing text must be held back in `_buffer`."""
        hold_from = len(text)

        bracket_idx = text.rfind("[")
        if (
            bracket_idx != -1
            and "]" not in text[bracket_idx:]
            and (len(text) - bracket_idx) <= _MAX_BRACKET_LOOKAHEAD
        ):
            hold_from = min(hold_from, bracket_idx)

        targets = [CANARY_PREFIX]
        if self.canary_token:
            targets.append(self.canary_token)

        for target in targets:
            max_k = min(len(target) - 1, len(text))
            for k in range(1, max_k + 1):
                if target.startswith(text[-k:]):
                    hold_from = min(hold_from, len(text) - k)

        return hold_from

    def feed(self, chunk_text: str) -> str:
        """Feeds a streamed text chunk and returns only safe, sanitized text."""
        if self.canary_triggered:
            return ""
        if not chunk_text:
            return ""

        self._buffer += chunk_text

        if self._contains_canary(self._buffer):
            self.canary_triggered = True
            self._buffer = ""
            return ""

        self._buffer = self._restore_placeholders(self._buffer)
        hold_from = self._compute_hold_index(self._buffer)

        emit = self._buffer[:hold_from]
        self._buffer = self._buffer[hold_from:]
        return emit

    def flush(self) -> str:
        """Flushes any remaining buffered text at end of stream unless canary triggered."""
        if self.canary_triggered:
            self._buffer = ""
            return ""

        if self._contains_canary(self._buffer):
            self.canary_triggered = True
            self._buffer = ""
            return ""

        remaining = self._restore_placeholders(self._buffer)
        self._buffer = ""
        return remaining
