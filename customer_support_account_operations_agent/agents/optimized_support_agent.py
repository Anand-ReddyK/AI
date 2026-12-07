"""
The Hardened & Accelerated Support Agent.
Preserves all guardrails while adding:
1. SemanticCache lookup right after input_firewall (0 LLM tokens on static FAQ hits)
2. Dynamic TieredModelRouter powered by gemini-decision-1 (FAST vs REASONING dispatch)
3. Cache write-back gating (never stores blocked, canary-leaked, or stateful-tool turns)
"""

import sys
from pathlib import Path
from typing import Optional

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode, tools_condition

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


from utils.llm_provider import get_chat_model, extract_text_from_response
from customer_support_account_operations_agent.agents.state import OptimizedSupportState
from customer_support_account_operations_agent.agents.hardened_support_agent import (
    HARDENED_BASE_SYSTEM_PROMPT,
    _clone_masker_with_fresh_vault,
)
from customer_support_account_operations_agent.tools.policy_tools import search_billing_policy
from customer_support_account_operations_agent.tools.guarded_account_tools import (
    create_guarded_account_tools,
)
from customer_support_account_operations_agent.security.pii_masker import PresidioPIIMasker
from customer_support_account_operations_agent.security.injection_shield import InjectionShield
from customer_support_account_operations_agent.security.action_guard import (
    ActionPolicyConfig,
    DeterministicActionGuard,
)
from customer_support_account_operations_agent.optimization.semantic_cache import SemanticCache
from customer_support_account_operations_agent.optimization.model_router import TieredModelRouter

STATEFUL_TOOL_NAMES = {"get_customer_account", "issue_refund", "rotate_api_key"}

def create_optimized_support_agent(
    injection_threshold: float = 0.05,
    authorized_account_id: Optional[str] = None,
    action_policy: Optional[ActionPolicyConfig] = None,
    injection_shield: Optional[InjectionShield] = None,
    pii_masker: Optional[PresidioPIIMasker] = None,
    semantic_cache: Optional[SemanticCache] = None,
    model_router: Optional[TieredModelRouter] = None,
):
    """Builds the hardened + semantic-cached + tiered-routed LangGraph agent."""
    base_masker = pii_masker or PresidioPIIMasker()
    shield = injection_shield or InjectionShield(threshold=injection_threshold)
    guard = DeterministicActionGuard(policy=action_policy)
    cache = semantic_cache or SemanticCache()
    router = model_router or TieredModelRouter()

    guarded_tools = [search_billing_policy] + create_guarded_account_tools(
        guard=guard,
        authorized_account_id=authorized_account_id,
    )

    fast_llm = get_chat_model(
        model_name=router.fast_spec.model_name,
        provider=router.fast_spec.provider,
        temperature=0.0,
    ).bind_tools(guarded_tools)

    reasoning_llm = get_chat_model(
        model_name=router.reasoning_spec.model_name,
        provider=router.reasoning_spec.provider,
        temperature=0.0,
    ).bind_tools(guarded_tools)

    hardened_system_prompt = HARDENED_BASE_SYSTEM_PROMPT + shield.get_system_prompt_addition()

    # 1. Inbound Security Firewall (PII Mask -> Normalize -> Prompt Guard -> XML Sandbox)
    def input_firewall_node(state: OptimizedSupportState):
        messages = list(state["messages"])
        last_msg = messages[-1]
        raw_text = extract_text_from_response(last_msg)

        session_masker = _clone_masker_with_fresh_vault(base_masker, state.get("pii_vault"))
        masked_text, _ = session_masker.mask(raw_text)
        shield_result = shield.inspect_input(masked_text)

        if not shield_result.is_safe:
            sanitized_human = HumanMessage(id=last_msg.id, content=shield_result.normalized_text)
            refusal_ai = AIMessage(content=shield_result.refusal_message)
            return {
                "messages": [sanitized_human, refusal_ai],
                "pii_vault": session_masker.vault,
                "security_blocked": True,
                "blocked_reason": shield_result.blocked_reason or "Injection detected",
                "normalized_query": shield_result.normalized_text,
                "cache_hit": False,
                "cache_similarity": 0.0,
                "cache_latency_ms": 0.0,
                "selected_tier": "BLOCKED",
                "selected_provider": "none",
                "selected_model": "none",
                "routing_latency_ms": 0.0,
                "decision_input_tokens": 0,
                "used_stateful_tools": False,
            }
        
        sandboxed_human = HumanMessage(id=last_msg.id, content=shield_result.sandboxed_prompt)
        return {
            "messages": [sandboxed_human],
            "pii_vault": session_masker.vault,
            "security_blocked": False,
            "blocked_reason": "",
            "normalized_query": shield_result.normalized_text,
            "cache_hit": False,
            "cache_similarity": 0.0,
            "cache_latency_ms": 0.0,
            "selected_tier": "",
            "selected_provider": "",
            "selected_model": "",
            "routing_latency_ms": 0.0,
            "decision_input_tokens": 0,
            "used_stateful_tools": False,
        }
    
    def route_after_firewall(state: OptimizedSupportState) -> str:
        return "blocked" if state.get("security_blocked") else "safe"
    
    # 2. Semantic Cache Lookup (Uses clean PII-masked normalized_query, NOT XML wrapper)
    def cache_lookup_node(state: OptimizedSupportState):
        clean_query = state.get("normalized_query", "")
        res = cache.lookup(clean_query)

        if res.hit and res.response:
            # print("-"*30, "Cache Hit", "-"*30)
            # print("Search Query:", state.get("normalized_query", ""))
            # print("Hit Query:", res.response)
            return {
                "messages": [AIMessage(content=res.response)],
                "cache_hit": True,
                "cache_similarity": res.similarity_score,
                "cache_latency_ms": res.latency_ms,
                "selected_tier": "CACHE",
                "selected_provider": "qdrant",
                "selected_model": "semantic-cache",
            }

        return {
            "cache_hit": False,
            "cache_similarity": res.similarity_score,
            "cache_latency_ms": res.latency_ms,
        }
    
    def route_after_cache(state: OptimizedSupportState) -> str:
        return "hit" if state.get("cache_hit") else "miss"
    
    # 3. Tiered Model Router (gemini-decision-1)
    def model_router_node(state: OptimizedSupportState):
        clean_query = state.get("normalized_query", "")
        decision = router.route(clean_query)
        return {
            "selected_tier": decision.tier,
            "selected_provider": decision.spec.provider,
            "selected_model": decision.spec.model_name,
            "routing_latency_ms": decision.routing_latency_ms,
            "decision_input_tokens": decision.decision_input_tokens,
        }
    
    # 4. Dynamic Tier Agent Node
    def agent_node(state: OptimizedSupportState):
        messages = list(state["messages"])
        if not messages or not isinstance(messages[0], SystemMessage):
            full_messages = [SystemMessage(content=hardened_system_prompt)] + messages
        else:
            full_messages = messages

        active_llm = fast_llm if state.get("selected_tier") == "FAST" else reasoning_llm
        response = active_llm.invoke(full_messages)
        return {"messages": [response]}
    
    # 5. Outbound Firewall + Cache Write-Back Gate
    def output_firewall_node(state: OptimizedSupportState):
        messages = list(state["messages"])
        last_msg = messages[-1]
        raw_output = extract_text_from_response(last_msg)

        # Detect if any stateful account tool was invoked during this run
        used_stateful = False
        for msg in messages:
            if isinstance(msg, AIMessage) and getattr(msg, "tool_calls", None):
                if any(tc.get("name") in STATEFUL_TOOL_NAMES for tc in msg.tool_calls):
                    used_stateful = True
                    break

        # Step A: Canary leakage check
        compromised, checked_text = shield.inspect_output(raw_output)
        preserved_usage = getattr(last_msg, "usage_metadata", None)
        preserved_meta = getattr(last_msg, "response_metadata", {})
        if compromised:
            return {
                "messages": [
                    AIMessage(
                        id=last_msg.id,
                        content=checked_text,
                        usage_metadata=preserved_usage,
                        response_metadata=preserved_meta,
                    )
                ],
                "used_stateful_tools": used_stateful,
            }

        # Step B: Restore non-sensitive PII while keeping credentials redacted
        session_masker = _clone_masker_with_fresh_vault(base_masker, state.get("pii_vault"))
        restored_text = session_masker.restore(checked_text, redact_credentials=True)

        # Step C: Store ONLY safe, stateless responses from cache misses
        if not state.get("cache_hit"):
            cache.store(
                query=state.get("normalized_query", ""),
                response=restored_text,
                used_stateful_tools=used_stateful,
                security_blocked=bool(state.get("security_blocked")),
            )

        return {
            "messages": [
                AIMessage(
                    id=last_msg.id,
                    content=restored_text,
                    usage_metadata=preserved_usage,
                    response_metadata=preserved_meta,
                )
            ],
            "used_stateful_tools": used_stateful,
        }
    

    workflow = StateGraph(OptimizedSupportState)
    workflow.add_node("input_firewall", input_firewall_node)
    workflow.add_node("cache_lookup", cache_lookup_node)
    workflow.add_node("model_router", model_router_node)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", ToolNode(guarded_tools))
    workflow.add_node("output_firewall", output_firewall_node)

    workflow.add_edge(START, "input_firewall")
    workflow.add_conditional_edges(
        "input_firewall",
        route_after_firewall,
        {"blocked": END, "safe": "cache_lookup"},
    )
    workflow.add_conditional_edges(
        "cache_lookup",
        route_after_cache,
        {"hit": "output_firewall", "miss": "model_router"}
    )
    workflow.add_edge("model_router", "agent")
    workflow.add_conditional_edges(
        "agent",
        tools_condition,
        {"tools": "tools", END: "output_firewall"}
    )
    workflow.add_edge("tools", "agent")
    workflow.add_edge("output_firewall", END)

    return workflow.compile()


