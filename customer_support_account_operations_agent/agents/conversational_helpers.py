"""
Pure multi-turn helper utilities for the conversational support agent.
Handles vault-preserving PII masker cloning, per-turn message slicing,
stateful tool usage detection, conversation context formatting, and
hybrid cached-reference prompt construction.
"""

import copy
import re
import sys
from pathlib import Path
from typing import Optional, Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from customer_support_account_operations_agent.agents.optimized_support_agent import (
    STATEFUL_TOOL_NAMES,
)
from customer_support_account_operations_agent.security.pii_masker import PresidioPIIMasker
from utils.llm_provider import extract_text_from_response

_PLACEHOLDER_PATTERN = re.compile(r"^\[([A-Z_]+)_(\d+)\]$")
_SANDBOX_TAG_PATTERN = re.compile(r"</?untrusted_user_input>")


def clone_masker_with_vault(
    base_masker: PresidioPIIMasker,
    vault: Optional[dict[str, str]] = None,
) -> PresidioPIIMasker:
    """
    Shares heavy spaCy/Presidio NLP engines while isolating per-session PII vaults.
    Reconstructs entity counters from existing placeholder indices so Turn 2+
    never collides with or overwrites placeholders minted in earlier turns.
    """
    session_masker = copy.copy(base_masker)
    session_masker.vault = dict(vault) if vault else {}
    session_masker.reverse_vault = {v: k for k, v in session_masker.vault.items()}
    counters: dict[str, int] = {}
    for placeholder in session_masker.vault:
        match = _PLACEHOLDER_PATTERN.match(placeholder)
        if match:
            entity_type = match.group(1)
            index = int(match.group(2))
            if index > counters.get(entity_type, 0):
                counters[entity_type] = index
    session_masker.counters = counters
    return session_masker


def get_current_turn_messages(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """
    Returns the slice of messages belonging to the current turn, starting from
    the most recent HumanMessage (or all messages if no HumanMessage exists).
    """
    for idx in range(len(messages) - 1, -1, -1):
        if isinstance(messages[idx], HumanMessage):
            return list(messages[idx:])
    return list(messages)


def did_current_turn_use_stateful_tools(
    messages: Sequence[BaseMessage],
    stateful_tool_names: set[str] = STATEFUL_TOOL_NAMES,
) -> bool:
    """
    Returns True if any AIMessage in the current turn invoked a stateful account tool.
    Ignores tool calls from earlier turns in the conversation history.
    """
    for msg in get_current_turn_messages(messages):
        if isinstance(msg, AIMessage):
            tool_calls = getattr(msg, "tool_calls", None)
            if tool_calls and any(tc.get("name") in stateful_tool_names for tc in tool_calls):
                return True
    return False


def _clean_message_text(message: BaseMessage, max_chars: int = 400) -> str:
    """Extracts text, strips sandbox delimiter tags, and truncates safely."""
    raw = extract_text_from_response(message)
    cleaned = _SANDBOX_TAG_PATTERN.sub("", raw).strip()
    if not cleaned:
        return ""
    if len(cleaned) > max_chars:
        return cleaned[: max_chars - 3].rstrip() + "..."
    return cleaned


def format_conversation_context(
    messages: Sequence[BaseMessage],
    max_turns: int = 4,
    max_chars_per_message: int = 400,
) -> str:
    """
    Formats recent prior HumanMessage / AIMessage turns as compact text for
    TieredModelRouter.route(..., conversation_context=...), excluding the
    trailing current-turn HumanMessage (if present) and intermediate tool chatter.
    """
    if not messages or max_turns <= 0:
        return ""

    if isinstance(messages[-1], HumanMessage):
        prior_messages = messages[:-1]
    else:
        prior_messages = messages

    formatted_entries: list[str] = []
    for msg in prior_messages:
        if isinstance(msg, ToolMessage):
            continue
        if isinstance(msg, HumanMessage):
            text = _clean_message_text(msg, max_chars=max_chars_per_message)
            if text:
                formatted_entries.append(f"User: {text}")
        elif isinstance(msg, AIMessage):
            text = _clean_message_text(msg, max_chars=max_chars_per_message)
            if text:
                formatted_entries.append(f"Assistant: {text}")

    if not formatted_entries:
        return ""

    recent_entries = formatted_entries[-(max_turns * 2) :]
    return "\n".join(recent_entries)


def build_cached_reference_block(cached_answer: str) -> str:
    """
    Builds a prompt-injection-safe cached reference block for multi-turn hybrid
    cache hits so the LLM can adapt verified standalone answers when appropriate
    or fall back to tools when conversation context requires it.
    """
    cleaned_answer = (cached_answer or "").strip()
    return (
        "<cached_reference>\n"
        "This is a previously verified standalone policy answer from semantic cache:\n"
        f"{cleaned_answer}\n\n"
        "Instructions: Use and adapt this reference if it accurately and completely answers "
        "the user's current turn given the conversation history without re-running retrieval "
        "tools. Otherwise, ignore it and call the needed tools.\n"
        "</cached_reference>"
    )
