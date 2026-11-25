"""
Typed State Definition for Customer Support & Operations Agent.
"""

from typing import Annotated, Sequence
from typing_extensions import TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class SupportAgantState(TypedDict):
    """
    MessagesState holding conversational turns and tool calls
    """

    messages: Annotated[Sequence[BaseMessage], add_messages]

class HardenedSupportState(TypedDict):
    """
    Security-hardened LangGraph state carrying per-request PII vaults and firewall flags.
    """

    messages: Annotated[Sequence[BaseMessage], add_messages]
    pii_vault: dict[str, str]
    security_blocked: bool
    blocked_reason: str