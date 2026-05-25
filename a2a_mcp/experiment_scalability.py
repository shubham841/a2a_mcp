"""
Experiment: Scalability — how do latency metrics grow as agent count grows?

For each agent count N (default: 1, 3, 5):
    - Build a fresh A2AToolClient and register the first N agents from the
      ordered list below (receiver is always first since the email always
      goes to the receiver).
    - For each email: run list_remote_agents() + fetch_mcp() per registered
      agent (the MCP path), then create_task() to the receiver.
    - Capture total / agent_discovery / mcp_fetch / task_delegation latencies.

The pipeline (receiver -> categorizer -> specialist -> MongoDB) runs every
time, so the email is fully processed at every N. What changes is how many
agents the *experiment client* discovers and fetches MCPs for, isolating the
scalability cost of MCP-based orchestration.

Required running services:
    - db/server.py              (port 9000)
    - main.py                   (all 8 A2A agent servers, 10022 + 10025-10031)
    - launch_mcp_servers.py     (all 7 MCP servers, 12000-12006)

Usage:
    python experiment_scalability.py [--n 30] [--counts 1 3 5] [--shuffle] [--seed 42]
    --n 0 (or --n all) processes the entire dataset per agent count.
"""

import argparse
import asyncio
import json
import random
import time
from datetime import datetime

import numpy as np
from clients.a2a_tool_client import A2AToolClient

from experiment_mcp_vs_hardcoded import (
    stats,
    correlation,
    _ms,
    _block_ms,
)


# Ordered list — registering first N gives [receiver, categorizer, credit, fraud, faq, loan, support].
# Receiver is always first because the email is always sent to the receiver.
AGENT_POOL = [
    ("email_receiver",    "http://localhost:10025"),
    ("email_categorizer", "http://localhost:10026"),
    ("credit",            "http://localhost:10027"),
    ("fraud",             "http://localhost:10028"),
    ("faq",               "http://localhost:10029"),
    ("loan_inquiry",      "http://localhost:10030"),
    ("banking_support",   "http://localhost:10031"),
]
RECEIVER_URL = AGENT_POOL[0][1]
DATASET_PATH = "email_dataset.json"
RESULTS_PATH = "experiment_scalability_results.json"


# ----------------------------- per-email runner -----------------------------

def discover_with_mcp(client):
    t0 = time.perf_counter()
    agents = client.list_remote_agents()
    discovery = time.perf_counter() - t0

    mcp_total = 0.0
    for agent in agents:
        mcp_url = agent.get("mcp_url")
        if not mcp_url:
            continue
        t = time.perf_counter()
        try:
            client.fetch_mcp(mcp_url)
            mcp_total += time.perf_counter() - t
        except Exception:
            pass
    return discovery, mcp_total, len(agents)


async def process_email(client, email, agent_count):
    prompt = f"please process this email: {json.dumps(email)}"

    discovery_lat, mcp_lat, n_seen = discover_with_mcp(client)

    t0 = time.perf_counter()
    try:
        response = await client.create_task(RECEIVER_URL, prompt)
        success, error = True, None
    except Exception as e:
        response = ""
        success, error = False, f"{type(e).__name__}: {e}"
    total_lat = time.perf_counter() - t0

    inner = getattr(client, "last_metrics", {}) or {}

    return {
        "id": email.get("id"),
        "category": email.get("category", "unknown"),
        "agent_count": agent_count,
        "agents_discovered": n_seen,
        "discovery_latency": discovery_lat,
        "mcp_fetch_latency": mcp_lat,
        "task_delegation_latency": float(inner.get("task_delegation_latency", 0.0)),
        "total_latency": total_lat,
        "response_size": len(response or ""),
        "success": success,
        "error": error,
    }


# ----------------------------- aggregation -----------------------------

def aggregate(records):
    """Group records by agent_count and produce stats per group."""
    by_count = {}
    for r in records:
        by_count.setdefault(r["agent_count"], []).append(r)

    out = {}
    for n, rs in by_count.items():
        successful = [r for r in rs if r["success"]]
        all_lat = [r["total_latency"] for r in successful]
        complexity_label = [0 if r["category"] == "simple" else 1 for r in successful]

        per_complexity = {}
        for tag, label in (("simple", 0), ("complex", 1)):
            tier = [r for r, c in zip(successful, complexity_label) if c == label]
            per_complexity[tag] = {
                "count": len(tier),
                **stats([r["total_latency"] for r in tier]),
            }

        out[n] = {
            "total_runs": len(rs),
            "succeeded": len(successful),
            "failed": len(rs) - len(successful),
            "agents_registered": n,
            "agents_discovered_avg":
                float(np.mean([r["agents_discovered"] for r in successful])) if successful else 0.0,
            "overall": stats(all_lat),
            "agent_discovery_latency": stats([r["discovery_latency"] for r in successful]),
            "mcp_fetch_latency": stats([r["mcp_fetch_latency"] for r in successful]),
            "task_delegation_latency": stats([r["task_delegation_latency"] for r in successful]),
            "by_complexity": per_complexity,
            "correlation_complexity_vs_latency": correlation(
                [float(c) for c in complexity_label], all_lat
            ),
        }
    return out


# ----------------------------- humanize -----------------------------

def humanize(summary, n_per_count):
    """Produce a reader-friendly version of the per-N summary."""
    counts = sorted(summary.keys())

    pretty_per_count = {}
    for n in counts:
        block = summary[n]
        pretty_per_count[str(n)] = {
            "agents_registered": block["agents_registered"],
            "agents_discovered_avg": round(block["agents_discovered_avg"], 2),
            "succeeded": f"{block['succeeded']}/{block['total_runs']}",
            "total_latency_ms":            _block_ms(block["overall"]),
            "agent_discovery_latency_ms":  _block_ms(block["agent_discovery_latency"]),
            "mcp_fetch_latency_ms":        _block_ms(block["mcp_fetch_latency"]),
            "task_delegation_latency_ms":  _block_ms(block["task_delegation_latency"]),
            "by_complexity_ms": {
                tier: {
                    "count": block["by_complexity"][tier]["count"],
                    **{k: _ms(block["by_complexity"][tier][f"{k}_latency"])
                       for k in ("avg", "median", "p95", "stddev", "min", "max")},
                }
                for tier in ("simple", "complex")
            },
            "complexity_correlation_with_latency":
                round(block["correlation_complexity_vs_latency"], 3),
        }

    # Scalability trend tables — easy to plot
    trend = {
        "agent_counts": counts,
        "agent_discovery_latency_ms_avg":
            [_ms(summary[n]["agent_discovery_latency"]["avg_latency"]) for n in counts],
        "agent_discovery_latency_ms_median":
            [_ms(summary[n]["agent_discovery_latency"]["median_latency"]) for n in counts],
        "mcp_fetch_latency_ms_avg":
            [_ms(summary[n]["mcp_fetch_latency"]["avg_latency"]) for n in counts],
        "mcp_fetch_latency_ms_median":
            [_ms(summary[n]["mcp_fetch_latency"]["median_latency"]) for n in counts],
        "task_delegation_latency_ms_avg":
            [_ms(summary[n]["task_delegation_latency"]["avg_latency"]) for n in counts],
        "total_latency_ms_avg":
            [_ms(summary[n]["overall"]["avg_latency"]) for n in counts],
    }

    # Per-agent normalized cost — does discovery scale linearly with N?
    per_agent_cost = {
        "agent_counts": counts,
        "discovery_ms_per_agent": [
            round(_ms(summary[n]["agent_discovery_latency"]["avg_latency"]) / n, 2) if n > 0 else 0.0
            for n in counts
        ],
        "mcp_fetch_ms_per_agent": [
            round(_ms(summary[n]["mcp_fetch_latency"]["avg_latency"]) / n, 2) if n > 0 else 0.0
            for n in counts
        ],
    }

    # Headline
    if len(counts) >= 2:
        n_min, n_max = counts[0], counts[-1]
        d_min = _ms(summary[n_min]["agent_discovery_latency"]["avg_latency"])
        d_max = _ms(summary[n_max]["agent_discovery_latency"]["avg_latency"])
        f_min = _ms(summary[n_min]["mcp_fetch_latency"]["avg_latency"])
        f_max = _ms(summary[n_max]["mcp_fetch_latency"]["avg_latency"])
        t_min = _ms(summary[n_min]["overall"]["avg_latency"])
        t_max = _ms(summary[n_max]["overall"]["avg_latency"])

        scale_factor_d = (d_max / d_min) if d_min > 0 else float("inf")
        scale_factor_f = (f_max / f_min) if f_min > 0 else float("inf")

        confidence = (
            "Sample size per agent count is small (n<30) — magnitudes are "
            "indicative, not statistically tight."
            if n_per_count < 30
            else "Sample size per agent count is large enough for stable averages."
        )

        headline = {
            f"discovery_at_{n_min}_agent_ms": d_min,
            f"discovery_at_{n_max}_agents_ms": d_max,
            f"discovery_scale_factor_{n_min}_to_{n_max}": round(scale_factor_d, 2),
            f"mcp_fetch_at_{n_min}_agent_ms": f_min,
            f"mcp_fetch_at_{n_max}_agents_ms": f_max,
            f"mcp_fetch_scale_factor_{n_min}_to_{n_max}": round(scale_factor_f, 2),
            f"total_at_{n_min}_agent_ms": t_min,
            f"total_at_{n_max}_agents_ms": t_max,
            "interpretation": (
                f"Going from {n_min} to {n_max} registered agents: "
                f"agent discovery grew {scale_factor_d:.2f}x ({d_min:.1f} -> {d_max:.1f} ms avg), "
                f"MCP fetch grew {scale_factor_f:.2f}x ({f_min:.1f} -> {f_max:.1f} ms avg). "
                f"Total latency went {t_min:.1f} -> {t_max:.1f} ms. {confidence}"
            ),
        }
    else:
        headline = None

    return {
        "headline": headline,
        "by_agent_count": pretty_per_count,
        "scalability_trend": trend,
        "per_agent_cost_ms": per_agent_cost,
        "metric_definitions": {
            "agents_registered":
                "Number of agents the experiment client knows about (N).",
            "agents_discovered_avg":
                "Average number of agents that responded to /.well-known/agent.json. "
                "Should equal agents_registered if all servers are healthy.",
            "total_latency_ms":
                "End-to-end wall-clock per email (ms): from submitting to receiver "
                "until response returned. Should not depend strongly on N.",
            "agent_discovery_latency_ms":
                "Time for list_remote_agents() (ms). Expected to grow roughly "
                "linearly with N (one agent.json fetch per registered agent).",
            "mcp_fetch_latency_ms":
                "Total time across all fetch_mcp() calls (ms). Expected to grow "
                "roughly linearly with N (one MCP fetch per registered agent).",
            "task_delegation_latency_ms":
                "Time inside the /tasks POST itself (ms). Should be ~constant "
                "across N because only one POST is made per email.",
            "scalability_trend":
                "Aligned arrays of avg latency vs agent count. Plot directly to "
                "show how each metric scales with N.",
            "per_agent_cost_ms":
                "Discovery / fetch latency divided by N. If MCP scales linearly, "
                "these stay flat across N. If they grow, the protocol is super-linear.",
        },
    }


# ----------------------------- driver -----------------------------

async def run_for_count(emails, n_agents, all_records):
    """Register first n_agents from AGENT_POOL and process every email."""
    client = A2AToolClient()
    registered = AGENT_POOL[:n_agents]
    for _, url in registered:
        client.add_remote_agent(url)

    print("=" * 70)
    print(f"AGENT_COUNT = {n_agents}: registered {[name for name, _ in registered]}")
    print("=" * 70)

    n = len(emails)
    mode_start = time.perf_counter()
    for i, email in enumerate(emails, 1):
        rec = await process_email(client, email, n_agents)
        all_records.append(rec)
        elapsed = time.perf_counter() - mode_start
        eta = (elapsed / i) * (n - i) if i > 0 else 0
        flag = "OK  " if rec["success"] else "FAIL"
        print(
            f"  [{i:3}/{n}] {flag} {rec['id']:18} {rec['category']:8} "
            f"discov={rec['discovery_latency']*1000:7.1f}ms "
            f"mcp={rec['mcp_fetch_latency']*1000:7.1f}ms "
            f"deleg={rec['task_delegation_latency']*1000:7.1f}ms "
            f"total={rec['total_latency']*1000:7.1f}ms (eta {int(eta)}s)"
        )


async def main(n_emails, counts, shuffle, seed):
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    if shuffle:
        random.Random(seed).shuffle(dataset)

    if n_emails <= 0 or n_emails > len(dataset):
        emails = dataset
    else:
        emails = dataset[:n_emails]

    print(f"Dataset: {DATASET_PATH} (total available: {len(dataset)})")
    print(f"Emails per agent count: {len(emails)}")
    cat_counts = {}
    for e in emails:
        cat_counts[e.get("category", "unknown")] = cat_counts.get(e.get("category", "unknown"), 0) + 1
    print(f"Category mix: {cat_counts}")
    print(f"Agent counts to test: {counts}")
    print(f"Total agent calls: {len(emails) * len(counts)}\n")

    all_records = []
    for n in counts:
        if n < 1 or n > len(AGENT_POOL):
            print(f"⚠ skipping invalid agent_count={n} (must be 1..{len(AGENT_POOL)})")
            continue
        await run_for_count(emails, n, all_records)
        print()

    summary = aggregate(all_records)
    pretty = humanize(summary, len(emails))

    final = {
        "experiment": "scalability_agent_count",
        "timestamp": datetime.now().isoformat(),
        "dataset": DATASET_PATH,
        "config": {
            "n_emails_per_count": len(emails),
            "agent_counts": counts,
            "shuffle": shuffle,
            "seed": seed,
        },
        "category_mix": cat_counts,
        "headline": pretty["headline"],
        "by_agent_count": pretty["by_agent_count"],
        "scalability_trend": pretty["scalability_trend"],
        "per_agent_cost_ms": pretty["per_agent_cost_ms"],
        "metric_definitions": pretty["metric_definitions"],
        "_note": "All times are milliseconds, rounded to 2 decimals.",
    }

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(final, f, indent=2, default=str)

    # Console summary
    print("=" * 70)
    print("SCALABILITY RESULTS")
    print("=" * 70)
    if pretty["headline"]:
        print(pretty["headline"]["interpretation"])
        print()

    print(f"{'N':>3}  {'discovery':>14}  {'mcp_fetch':>14}  {'delegation':>12}  {'total':>10}")
    print(f"{'':>3}  {'(avg ms)':>14}  {'(avg ms)':>14}  {'(avg ms)':>12}  {'(avg ms)':>10}")
    print("-" * 70)
    for n in sorted(summary.keys()):
        b = summary[n]
        print(
            f"{n:>3}  "
            f"{_ms(b['agent_discovery_latency']['avg_latency']):>14.2f}  "
            f"{_ms(b['mcp_fetch_latency']['avg_latency']):>14.2f}  "
            f"{_ms(b['task_delegation_latency']['avg_latency']):>12.2f}  "
            f"{_ms(b['overall']['avg_latency']):>10.2f}"
        )
    print()

    print("Per-agent cost (avg ms / N) — flat ⇒ linear scaling, growing ⇒ super-linear:")
    print(f"{'N':>3}  {'discovery/N':>14}  {'mcp_fetch/N':>14}")
    print("-" * 40)
    pac = pretty["per_agent_cost_ms"]
    for n, d, m in zip(pac["agent_counts"], pac["discovery_ms_per_agent"], pac["mcp_fetch_ms_per_agent"]):
        print(f"{n:>3}  {d:>14.2f}  {m:>14.2f}")

    print(f"\nResults written to: {RESULTS_PATH}")


def _parse_n(value):
    if value.lower() in ("all", "0"):
        return 0
    return int(value)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=_parse_n, default=15,
                   help="emails per agent count (default 15, 'all' or 0 = whole dataset)")
    p.add_argument("--counts", type=int, nargs="+", default=[1, 3, 5],
                   help="agent counts to test (default: 1 3 5; max per agent is 7)")
    p.add_argument("--shuffle", action="store_true")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    asyncio.run(main(args.n, args.counts, args.shuffle, args.seed))
