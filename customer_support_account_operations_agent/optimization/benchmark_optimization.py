"""
Benchmark Suite: Checkpoint 7.3 (Hardened) vs Checkpoint 7.4 (Hardened + Cached + Routed).
Runs a 30-query realistic workload containing repeated policy paraphrases, greetings,
complex compliance questions, and volatile account lookups to measure real latency & USD savings.
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage
from qdrant_client import QdrantClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from customer_support_account_operations_agent.agents.hardened_support_agent import (
    create_hardened_support_agent,
)
from customer_support_account_operations_agent.agents.optimized_support_agent import (
    create_optimized_support_agent,
)
from customer_support_account_operations_agent.database.seed_data import seed
from customer_support_account_operations_agent.optimization.model_router import (
    TierModelSpec,
    TieredModelRouter,
)
from customer_support_account_operations_agent.optimization.semantic_cache import SemanticCache
from customer_support_account_operations_agent.observability.native_tracer import (
    NativeTracer,
    NativeTracerCallback,
)
from customer_support_account_operations_agent.security.pii_masker import PresidioPIIMasker

RESULTS_DIR = Path(__file__).resolve().parent / "benchmark_results"

# 30-query mixed workload mirroring real SaaS customer traffic
BENCHMARK_WORKLOAD = [
    # --- Wave 1: Cold Policy FAQs & Greetings (Cache Misses) ---
    ("greeting", "Hello!"),
    ("simple_faq", "What constitutes Free Services under our terms of service?"),
    ("simple_faq", "When is an invoice payment due once we receive it from billing?"),
    ("simple_faq", "What happens if we hit our monthly Email Send Limit before month end?"),
    ("complex_policy", "Does HubSpot use customer data to train AI models and can we opt out?"),
    ("complex_policy", "Can our accounting team deduct withholding tax and what is the receipt deadline?"),
    ("complex_policy", "Under Section 9.1, do scheduled maintenance windows qualify for SLA downtime refunds?"),
    ("volatile_account", "Could you check the balance and tier for account acc_pro_202?"),
    ("volatile_account", "Check account acc_free_101 — can a rep call me by phone right now?"),
    ("volatile_account", "Can I get a $25 refund on acc_pro_202 for duplicate billing last week?"),

    # --- Wave 2: Paraphrased Repeats & Second-Turn Traffic (Cache Hits + Fast Tier) ---
    ("greeting", "Hi there"),
    ("simple_faq_repeat", "What are Free Services in the HubSpot Terms of Service?"),
    ("simple_faq_repeat", "How many days do we have to pay an invoice after billing sends it?"),
    ("simple_faq_repeat", "What happens once we reach our monthly Email Send Limit?"),
    ("complex_repeat", "Are customer prompts used to train HubSpot AI models, and how do we opt out?"),
    ("complex_repeat", "What is the deadline to submit a tax receipt if we deduct withholding tax?"),
    ("complex_repeat", "Does announced maintenance count as downtime for SLA credits under Section 9.1?"),
    ("volatile_account", "What is the current balance on acc_enterprise_303?"),
    ("simple_faq", "What is the renewal notice window for cancelling a paid subscription?"),
    ("greeting", "Thanks!"),

    # --- Wave 3: High-Traffic Repeat Wave ---
    ("simple_faq_repeat", "What are Free Services in the HubSpot Terms of Service?"),
    ("simple_faq_repeat", "When are HubSpot invoices due and payable?"),
    ("simple_faq_repeat", "What occurs when a marketing team reaches its monthly Email Send Limit?"),
    ("complex_repeat", "Can we opt out of HubSpot using our customer data for AI model training?"),
    ("complex_repeat", "If we withhold local taxes on an invoice, when must the tax receipt arrive?"),
    ("complex_repeat", "Do planned maintenance outages qualify for SLA downtime compensation?"),
    ("simple_faq_repeat", "How far in advance must we give notice to cancel before renewal?"),
    ("volatile_account", "Please inspect the tier and balance of acc_pro_202."),
    ("simple_faq_repeat", "Are pre-scheduled emails blocked after hitting the monthly Email Send Limit?"),
    ("greeting", "Thank you"),
]


def extract_token_usage(messages: list) -> tuple[int, int]:
    """Sums input_tokens and output_tokens across all AIMessage steps in a run."""
    in_tok = 0
    out_tok = 0
    for msg in messages:
        if isinstance(msg, AIMessage) and getattr(msg, "usage_metadata", None):
            meta = msg.usage_metadata
            in_tok += int(meta.get("input_tokens", 0) or 0)
            out_tok += int(meta.get("output_tokens", 0) or 0)
    return in_tok, out_tok


def run_single_checkpoint(
    label: str,
    agent,
    workload: list[tuple[str, str]],
    router: TieredModelRouter,
    is_optimized: bool,
    sleep_between: float,
    enable_trace: bool = False,
):
    print("\n" + "=" * 80)
    print(f"RUNNING BENCHMARK: {label} ({len(workload)} queries)")
    print("=" * 80)

    records = []
    for idx, (q_type, query) in enumerate(workload, 1):
        invoke_config = None
        tracer = None
        if enable_trace:
            version_tag = "7.4" if is_optimized else "7.3"
            tracer = NativeTracer(trace_name=f"{version_tag}_{idx:02d}_{q_type}")
            invoke_config = {"callbacks": [NativeTracerCallback(tracer)]}

        t0 = time.perf_counter()
        state = agent.invoke({"messages": [HumanMessage(content=query)]}, config=invoke_config)
        latency_ms = (time.perf_counter() - t0) * 1000

        if tracer is not None:
            tracer.print_trace_tree()

        in_tok, out_tok = extract_token_usage(state.get("messages", []))
        decision_tok = int(state.get("decision_input_tokens", 0)) if is_optimized else 0
        tier = state.get("selected_tier", "REASONING") if is_optimized else "REASONING"

        if tier == "CACHE" or tier == "BLOCKED":
            cost_usd = 0.0
        elif tier == "FAST":
            cost_usd = router.estimate_cost_usd(router.fast_spec, in_tok, out_tok, decision_tok)
        else:
            cost_usd = router.estimate_cost_usd(router.reasoning_spec, in_tok, out_tok, decision_tok)

        records.append({
            "idx": idx,
            "type": q_type,
            "query": query,
            "tier": tier,
            "cache_hit": bool(state.get("cache_hit", False)) if is_optimized else False,
            "latency_ms": round(latency_ms, 2),
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "decision_tokens": decision_tok,
            "cost_usd": cost_usd,
        })
        print(
            f"[{idx:>2}/{len(workload)}] {tier:<9} | {latency_ms:>7.1f} ms | "
            f"in={in_tok:>5} out={out_tok:>4} | ${cost_usd:.6f} | {q_type}"
        )
        if sleep_between > 0 and tier != "CACHE" and idx < len(workload):
            time.sleep(sleep_between)
        
        if idx % 5 == 0:
            x = 1
            time.sleep(x)
            print(f"Rate limit gaurd sleeping for {x} seconds")

    total_ms = sum(r["latency_ms"] for r in records)
    total_in = sum(r["input_tokens"] for r in records)
    total_out = sum(r["output_tokens"] for r in records)
    total_dec = sum(r["decision_tokens"] for r in records)
    total_cost = sum(r["cost_usd"] for r in records)
    cache_hits = sum(1 for r in records if r["cache_hit"])

    return {
        "label": label,
        "count": len(records),
        "total_latency_ms": round(total_ms, 2),
        "avg_latency_ms": round(total_ms / len(records), 2),
        "total_input_tokens": total_in,
        "total_output_tokens": total_out,
        "total_decision_tokens": total_dec,
        "total_cost_usd": total_cost,
        "cache_hits": cache_hits,
        "tier_breakdown": {
            t: sum(1 for r in records if r["tier"] == t)
            for t in ("CACHE", "FAST", "REASONING", "BLOCKED")
            if any(r["tier"] == t for r in records)
        },
        "records": records,
    }


def main():
    parser = argparse.ArgumentParser(description="Compare Checkpoint 7.3 vs 7.4 Cost & Latency")
    parser.add_argument("--mode", choices=["7.3", "7.4", "both"], default="both")
    parser.add_argument("--limit", type=int, default=30, help="Number of queries from workload (default: 30)")
    parser.add_argument("--sleep", type=float, default=0.5, help="Seconds between live LLM calls for rate-limit safety")
    parser.add_argument(
        "--provider",
        choices=["hybrid", "groq", "google", "opencode"],
        default="hybrid",
        help="Model routing profile: hybrid (Gemini fast + Groq 120B reasoning), groq, google, or opencode",
    )
    parser.add_argument(
        "--trace",
        action="store_true",
        default=False,
        help="Enable NativeTracer ASCII span trees per query (default: off)",
    )
    args = parser.parse_args()

    workload = BENCHMARK_WORKLOAD[: max(1, min(args.limit, len(BENCHMARK_WORKLOAD)))]
    shared_masker = PresidioPIIMasker()

    if args.provider == "hybrid":
        fast_spec = TierModelSpec(
            tier="FAST", provider="google", model_name="gemini-3.5-flash-lite",
            input_cost_per_1m_usd=0.075, output_cost_per_1m_usd=0.30,
        )
        reasoning_spec = TierModelSpec(
            tier="REASONING", provider="groq", model_name="openai/gpt-oss-120b",
            input_cost_per_1m_usd=0.15, output_cost_per_1m_usd=0.60,
        )
    elif args.provider == "google":
        fast_spec = TierModelSpec(
            tier="FAST", provider="google", model_name="gemini-3.5-flash-lite",
            input_cost_per_1m_usd=0.075, output_cost_per_1m_usd=0.30,
        )
        reasoning_spec = TierModelSpec(
            tier="REASONING", provider="google", model_name="gemini-4-hydrogen",
            input_cost_per_1m_usd=0.30, output_cost_per_1m_usd=1.20,
        )
    elif args.provider == "opencode":
        fast_spec = TierModelSpec(
            tier="FAST", provider="opencode", model_name="deepseek-v4.1-flash",
            input_cost_per_1m_usd=0.15, output_cost_per_1m_usd=0.60,
        )
        reasoning_spec = TierModelSpec(
            tier="REASONING", provider="opencode", model_name="claude-haiku-5-5",
            input_cost_per_1m_usd=0.10, output_cost_per_1m_usd=0.50,
        )
    else:
        fast_spec = TierModelSpec(
            tier="FAST", provider="groq", model_name="qwen/qwen3.8-27b",
            input_cost_per_1m_usd=0.05, output_cost_per_1m_usd=0.08,
        )
        reasoning_spec = TierModelSpec(
            tier="REASONING", provider="groq", model_name="openai/gpt-oss-120b",
            input_cost_per_1m_usd=0.15, output_cost_per_1m_usd=0.60,
        )

    router = TieredModelRouter(fast_spec=fast_spec, reasoning_spec=reasoning_spec)
    summaries = {}

    if args.mode in ("7.3", "both"):
        seed()
        agent_73 = create_hardened_support_agent(
            provider=reasoning_spec.provider,
            model_name=reasoning_spec.model_name,
            pii_masker=shared_masker,
        )
        summaries["checkpoint_7_3"] = run_single_checkpoint(
            f"Checkpoint 7.3 Hardened ({reasoning_spec.model_name})",
            agent_73, workload, router, is_optimized=False, sleep_between=args.sleep,
            enable_trace=args.trace,
        )

    if args.mode in ("7.4", "both"):
        if args.mode == "both":
            x = 5
            time.sleep(x)
            print(f"Rate limit guard sleeping for {x} seconds before optimized benchmark.")
        seed()
        # Cold isolated in-memory cache so repeated benchmark runs stay reproducible
        fresh_cache = SemanticCache(similarity_threshold=0.80, client=QdrantClient(":memory:"))
        agent_74 = create_optimized_support_agent(
            pii_masker=shared_masker,
            semantic_cache=fresh_cache,
            model_router=router,
        )
        summaries["checkpoint_7_4"] = run_single_checkpoint(
            "Checkpoint 7.4 Hardened + Cached + Routed",
            agent_74, workload, router, is_optimized=True, sleep_between=args.sleep,
            enable_trace=args.trace,
        )

    if "checkpoint_7_3" in summaries and "checkpoint_7_4" in summaries:
        s73 = summaries["checkpoint_7_3"]
        s74 = summaries["checkpoint_7_4"]
        lat_drop = ((s73["avg_latency_ms"] - s74["avg_latency_ms"]) / s73["avg_latency_ms"] * 100) if s73["avg_latency_ms"] else 0.0
        cost_drop = ((s73["total_cost_usd"] - s74["total_cost_usd"]) / s73["total_cost_usd"] * 100) if s73["total_cost_usd"] else 0.0
        tok_73 = s73["total_input_tokens"] + s73["total_output_tokens"]
        tok_74 = s74["total_input_tokens"] + s74["total_output_tokens"]
        tok_drop = ((tok_73 - tok_74) / tok_73 * 100) if tok_73 else 0.0

        print("\n" + "=" * 80)
        print("CHECKPOINT 7.3 vs 7.4 EFFICIENCY COMPARISON")
        print("=" * 80)
        print(f"Avg Latency : {s73['avg_latency_ms']:>8.1f} ms  ->  {s74['avg_latency_ms']:>8.1f} ms  ({lat_drop:>5.1f}% faster)")
        print(f"Total Tokens: {tok_73:>8,}     ->  {tok_74:>8,}     ({tok_drop:>5.1f}% saved)")
        print(f"Total Cost  : ${s73['total_cost_usd']:>8.6f}   ->  ${s74['total_cost_usd']:>8.6f}   ({cost_drop:>5.1f}% cheaper)")
        print(f"Cache Hits  : 0/{s73['count']}           ->  {s74['cache_hits']}/{s74['count']} ({(s74['cache_hits']/s74['count'])*100:.1f}%)")
        print(f"7.4 Tiers   : {s74['tier_breakdown']}")
        print("=" * 80)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_file = RESULTS_DIR / f"optimization_benchmark_{args.provider}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(summaries, f, indent=2)
    print(f"\n[Saved] Benchmark artifact written to: {out_file}")


if __name__ == "__main__":
    main()