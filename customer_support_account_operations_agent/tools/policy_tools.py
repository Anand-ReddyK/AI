"""
Policy RAG Tools:
Allows agent to search terms of service and billing policies.
"""

import sys
import threading
from pathlib import Path
from langchain_core.tools import tool

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from customer_support_account_operations_agent.retrieval.policy_retriever import PolicyRetriever

# Thread-safe lazy singleton + query lock (LangGraph ToolNode runs parallel tool calls in threads,
# and local Qdrant holds an exclusive file lock on local_qdrant_db)
_policy_retriever = None
_retriever_lock = threading.Lock()


def get_retriever() -> PolicyRetriever:
    """Thread-safe lazy singleton for policy retriever (double-checked locking)."""
    global _policy_retriever
    if _policy_retriever is None:
        with _retriever_lock:
            if _policy_retriever is None:
                _policy_retriever = PolicyRetriever(use_reranker=True)
    return _policy_retriever


@tool
def search_billing_policy(query: str) -> str:
    """
    Searches the official HubSpot Terms of Service, Acceptable Use Policy, Product Specific Terms,
    and billing policies—including subscription renewals, refunds, cancellation windows, SLA uptime,
    AI data/training & output ownership, prohibited uses (penetration testing / reverse engineering),
    and tier-based support entitlements (such as phone support eligibility).
    ALWAYS invoke this tool before answering ANY policy, legal terms, acceptable-use, or support-tier question.
    """
    retriever = get_retriever()
    with _retriever_lock:
        return retriever.retrieve(query=query, top_k=5)