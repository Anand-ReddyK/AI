"""
Policy RAG Tools:
Allows agent to search terms of service and billing policies.
"""

import sys
from pathlib import Path
from langchain_core.tools import tool

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from customer_support_account_operations_agent.retrieval.policy_retriever import PolicyRetriever

# Lazy singleton instance
_policy_retriever = None

def get_retriever() -> PolicyRetriever:
    """Lazy singleton for policy retriever."""
    global _policy_retriever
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
    return retriever.retrieve(query=query, top_k=5)