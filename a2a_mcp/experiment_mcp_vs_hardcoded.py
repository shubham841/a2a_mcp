"""
Experiment: MCP overhead — with MCP discovery vs hardcoded routing.

Both modes process the same emails through the real pipeline:
    Email_Receiver -> Categorizer -> {credit | fraud | faq | loan | support} -> MongoDB

Mode `with_mcp`:
    Run list_remote_agents() and fetch_mcp() on every email before delegating.
    Captures the discovery + MCP-fetch cost on top of the actual /tasks call.

Mode `without_mcp`:
    Skip discovery and MCP retrieval. Hardcoded receiver URL.

Per mode and per (mode, complexity) tier, computes:
    avg_latency, median_latency, p95_latency, stddev_latency, min, max
plus complexity↔latency Pearson correlation.

Usage:
    python experiment_mcp_vs_hardcoded.py [--n 30] [--shuffle] [--seed 42]
    --n 0 (or --n all) processes the entire dataset.
"""

import argparse
import asyncio
import json
import random
import time
from datetime import datetime

import numpy as np
from clients.a2a_tool_client import A2AToolClient


# --- CONFIG ---
RECEIVER_URL = "http://localhost:10025"
ALL_AGENT_URLS = [
    "http://localhost:10025",  # email_receiver
    "http://localhost:10026",  # email_categorizer
    "http://localhost:10027",  # credit_application
    "http://localhost:10028",  # fraud_reporting
    "http://localhost:10029",  # faq
    "http://localhost:10030",  # loan_inquiry
    "http://localhost:10031",  # banking_support
]
DATASET_PATH = "email_dataset.json"
RESULTS_PATH = "experiment_mcp_vs_hardcoded_results.json"


# --- METRICS ---
def stats(latencies):
    if not latencies:
        return {
            "count": 0, "avg_latency": 0.0, "median_latency": 0.0,
            "p95_latency": 0.0, "stddev_latency": 0.0,
            "min_latency": 0.0, "max_latency": 0.0,
        }
    arr = np.array(latencies, dtype=float)
    return {
        "count": int(arr.size),
        "avg_latency": float(np.mean(arr)),
        "median_latency": float(np.median(arr)),
        "p95_latency": float(np.percentile(arr, 95)),
        "stddev_latency": float(np.std(arr)),
        "min_latency": float(np.min(arr)),
        "max_latency": float(np.max(arr)),
    }


def correlation(xs, ys):
    if len(xs) < 2 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return 0.0
    return float(np.corrcoef(xs, ys)[0, 1])


# --- DISCOVERY (MCP) ---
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
    return discovery, mcp_total


# --- PER-EMAIL ---
async def process_email(client, email, mode):
    prompt = f"please process this email: {json.dumps(email)}"

    discovery_lat = 0.0
    mcp_lat = 0.0
    if mode == "with_mcp":
        discovery_lat, mcp_lat = discover_with_mcp(client)

    t0 = time.perf_counter()
    try:
        response = await client.create_task(RECEIVER_URL, prompt)
        success = True
        error = None
    except Exception as e:
        response = ""
        success = False
        error = f"{type(e).__name__}: {e}"
    total_lat = time.perf_counter() - t0

    # Read the per-call breakdown that A2AToolClient stashes after each create_task.
    inner = getattr(client, "last_metrics", {}) or {}

    return {
        "id": email.get("id"),
        "category": email.get("category", "unknown"),
        "mode": mode,
        "discovery_latency": discovery_lat,
        "mcp_fetch_latency": mcp_lat,
        "task_delegation_latency": float(inner.get("task_delegation_latency", 0.0)),
        "total_latency": total_lat,
        "response_size": len(response or ""),
        "success": success,
        "error": error,
    }


# --- MODE RUNNER ---
async def run_mode(emails, client, mode, all_records):
    """Process every email under `mode` and append each record to all_records."""
    n = len(emails)
    mode_start = time.perf_counter()
    for i, email in enumerate(emails, 1):
        rec = await process_email(client, email, mode)
        all_records.append(rec)
        elapsed = time.perf_counter() - mode_start
        eta = (elapsed / i) * (n - i) if i > 0 else 0
        flag = "OK  " if rec["success"] else "FAIL"
        extra = ""
        if mode == "with_mcp":
            extra = (
                f" discov={rec['discovery_latency']*1000:6.1f}ms"
                f" mcp={rec['mcp_fetch_latency']*1000:6.1f}ms"
            )
        breakdown = f" deleg={rec['task_delegation_latency']*1000:6.1f}ms"
        print(
            f"  [{i:3}/{n}] {flag} {rec['id']:18} {rec['category']:8} "
            f"total={rec['total_latency']*1000:7.1f}ms{extra}{breakdown} "
            f"(eta {int(eta)}s)"
        )


# --- AGGREGATION ---
def aggregate(records):
    """Per-mode stats + per-(mode, complexity) breakdown + correlation."""
    by_mode = {}
    for r in records:
        by_mode.setdefault(r["mode"], []).append(r)

    out = {}
    for mode, rs in by_mode.items():
        successful = [r for r in rs if r["success"]]
        all_lat = [r["total_latency"] for r in successful]
        complexity_label = [0 if r["category"] == "simple" else 1 for r in successful]
        sizes = [r["response_size"] for r in successful]

        per_complexity = {}
        for tag, label in (("simple", 0), ("complex", 1)):
            tier = [r for r, c in zip(successful, complexity_label) if c == label]
            per_complexity[tag] = {
                "count": len(tier),
                **stats([r["total_latency"] for r in tier]),
            }

        block = {
            "total_runs": len(rs),
            "succeeded": len(successful),
            "failed": len(rs) - len(successful),
            "overall": stats(all_lat),
            "agent_discovery_latency": stats(
                [r["discovery_latency"] for r in successful]
            ),
            "mcp_fetch_latency": stats(
                [r["mcp_fetch_latency"] for r in successful]
            ),
            "task_delegation_latency": stats(
                [r["task_delegation_latency"] for r in successful]
            ),
            "by_complexity": per_complexity,
            "correlation_complexity_vs_latency": correlation(
                [float(c) for c in complexity_label], all_lat
            ),
            "correlation_complexity_vs_response_size": correlation(
                [float(c) for c in complexity_label], [float(s) for s in sizes]
            ),
        }
        out[mode] = block
    return out


def overhead(summary):
    base = summary.get("without_mcp")
    mcp = summary.get("with_mcp")
    if not base or not mcp:
        return {}
    base_avg = base["overall"]["avg_latency"]
    mcp_avg = mcp["overall"]["avg_latency"]
    return {
        "without_mcp_avg_latency": base_avg,
        "with_mcp_avg_latency": mcp_avg,
        "absolute_overhead_seconds": mcp_avg - base_avg,
        "relative_overhead_percent": (
            (mcp_avg - base_avg) / base_avg * 100.0 if base_avg > 0 else 0.0
        ),
        "avg_discovery_seconds": mcp["agent_discovery_latency"]["avg_latency"],
        "avg_mcp_fetch_seconds": mcp["mcp_fetch_latency"]["avg_latency"],
    }


# --- HUMANIZE: convert seconds-based summary into a readable, ms-rounded shape ---
def _ms(seconds):
    return round(seconds * 1000.0, 2)


def _block_ms(stats_dict):
    """Convert a stats() block (seconds) into ms-rounded with cleaner keys."""
    return {
        "count": stats_dict["count"],
        "avg":    _ms(stats_dict["avg_latency"]),
        "median": _ms(stats_dict["median_latency"]),
        "p95":    _ms(stats_dict["p95_latency"]),
        "stddev": _ms(stats_dict["stddev_latency"]),
        "min":    _ms(stats_dict["min_latency"]),
        "max":    _ms(stats_dict["max_latency"]),
    }


def _is_zero_block(stats_dict):
    return all(stats_dict.get(k, 0.0) == 0.0 for k in
               ("avg_latency", "median_latency", "p95_latency", "max_latency"))


def _interpret_overhead(absolute_ms, percent, n_per_mode, with_mcp_block):
    """Produce a one-line plain-English interpretation of the overhead."""
    direction = "slower" if absolute_ms > 0 else "faster"
    confidence = (
        "Sample size is too small (n<30) for the overhead to be statistically meaningful."
        if n_per_mode < 30
        else "Sample size is large enough for the overhead to be informative."
    )
    discov_ms = _ms(with_mcp_block["agent_discovery_latency"]["avg_latency"])
    fetch_ms = _ms(with_mcp_block["mcp_fetch_latency"]["avg_latency"])
    return (
        f"with_mcp averaged {abs(absolute_ms):.1f} ms {direction} than without_mcp "
        f"({percent:+.1f}%). Of the with_mcp pipeline cost, agent discovery "
        f"averaged {discov_ms:.1f} ms and MCP fetch averaged {fetch_ms:.1f} ms. "
        f"{confidence}"
    )


def humanize_summary(summary, overhead_block, n_per_mode):
    """Build a reader-friendly version of the experiment results."""
    # Per-mode prettified blocks
    pretty_modes = {}
    for mode, block in summary.items():
        m = {
            "succeeded": f"{block['succeeded']}/{block['total_runs']}",
            "total_latency_ms": _block_ms(block["overall"]),
            "task_delegation_latency_ms": _block_ms(block["task_delegation_latency"]),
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
        # Skip MCP-only metrics in without_mcp mode (they're all zeros and just add noise)
        if not _is_zero_block(block["agent_discovery_latency"]):
            m["agent_discovery_latency_ms"] = _block_ms(block["agent_discovery_latency"])
        if not _is_zero_block(block["mcp_fetch_latency"]):
            m["mcp_fetch_latency_ms"] = _block_ms(block["mcp_fetch_latency"])
        pretty_modes[mode] = m

    # Headline + interpretation
    headline = None
    if overhead_block and "with_mcp" in summary:
        absolute_ms = _ms(overhead_block["absolute_overhead_seconds"])
        headline = {
            "without_mcp_total_avg_ms": _ms(overhead_block["without_mcp_avg_latency"]),
            "with_mcp_total_avg_ms":    _ms(overhead_block["with_mcp_avg_latency"]),
            "mcp_overhead_ms":          absolute_ms,
            "mcp_overhead_percent":     round(overhead_block["relative_overhead_percent"], 2),
            "interpretation": _interpret_overhead(
                absolute_ms,
                overhead_block["relative_overhead_percent"],
                n_per_mode,
                summary["with_mcp"],
            ),
        }

    return {
        "headline": headline,
        "modes": pretty_modes,
        "metric_definitions": {
            "total_latency_ms":
                "End-to-end wall-clock time per email (ms): time from submitting to "
                "receiver until response returned.",
            "task_delegation_latency_ms":
                "Time inside the /tasks POST itself (ms). Excludes any pre-call "
                "discovery or card fetching. The actual work (LLM call, DB write).",
            "agent_discovery_latency_ms":
                "Time for list_remote_agents() (ms). Only present in with_mcp mode. "
                "First call is slow (cold cache fetches all agent.json files); "
                "subsequent calls are sub-millisecond cache hits.",
            "mcp_fetch_latency_ms":
                "Total time across all fetch_mcp() calls per email (ms). Only present "
                "in with_mcp mode. Each registered agent's MCP is fetched separately.",
            "by_complexity_ms":
                "Total-latency stats split by complexity tier (simple vs complex emails).",
            "complexity_correlation_with_latency":
                "Pearson r between complexity (0=simple, 1=complex) and total_latency. "
                "Range -1..+1. Magnitude > 0.3 is meaningful at n>=30.",
        },
    }


# --- MAIN ---
async def main(n, shuffle, seed):
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    if shuffle:
        random.Random(seed).shuffle(dataset)

    if n <= 0 or n > len(dataset):
        emails = dataset
    else:
        emails = dataset[:n]

    print(f"Dataset: {DATASET_PATH} (total available: {len(dataset)})")
    print(f"Emails per mode: {len(emails)}")
    cat_counts = {}
    for e in emails:
        cat_counts[e.get("category", "unknown")] = cat_counts.get(e.get("category", "unknown"), 0) + 1
    print(f"Category mix: {cat_counts}")
    print(f"Total agent calls: {len(emails) * 2}\n")

    all_records = []  # populated incrementally by run_mode; flushed to CSV per email

    # Mode 1: without_mcp
    print("=" * 60)
    print("MODE 1/2: without_mcp (hardcoded URL, no discovery, no fetch_mcp)")
    print("=" * 60)
    nomcp_client = A2AToolClient()
    await run_mode(emails, nomcp_client, "without_mcp", all_records)

    # Mode 2: with_mcp
    print("\n" + "=" * 60)
    print("MODE 2/2: with_mcp (discovery + fetch_mcp before every email)")
    print("=" * 60)
    mcp_client = A2AToolClient()
    for url in ALL_AGENT_URLS:
        mcp_client.add_remote_agent(url)
    await run_mode(emails, mcp_client, "with_mcp", all_records)

    summary = aggregate(all_records)
    ov = overhead(summary)

    pretty = humanize_summary(summary, ov, len(emails))
    final = {
        "experiment": "mcp_vs_hardcoded",
        "timestamp": datetime.now().isoformat(),
        "dataset": DATASET_PATH,
        "config": {
            "n_emails_per_mode": len(emails),
            "shuffle": shuffle,
            "seed": seed,
        },
        "category_mix": cat_counts,
        "headline": pretty["headline"],
        "modes": pretty["modes"],
        "metric_definitions": pretty["metric_definitions"],
        "_note": "All times are milliseconds, rounded to 2 decimals.",
    }

    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(final, f, indent=2, default=str)

    # Console summary
    print("\n" + "=" * 60)
    print("FINAL RESULTS")
    print("=" * 60)
    for mode in ("without_mcp", "with_mcp"):
        s = summary.get(mode)
        if not s:
            continue
        o = s["overall"]
        sm = s["by_complexity"]["simple"]
        cx = s["by_complexity"]["complex"]
        print(f"\n{mode}:")
        print(f"  succeeded:   {s['succeeded']}/{s['total_runs']}")
        print(f"  total_latency           avg={o['avg_latency']*1000:8.1f}ms  "
              f"median={o['median_latency']*1000:8.1f}ms  "
              f"p95={o['p95_latency']*1000:8.1f}ms  "
              f"stddev={o['stddev_latency']*1000:8.1f}ms")
        ad = s["agent_discovery_latency"]
        mf = s["mcp_fetch_latency"]
        td = s["task_delegation_latency"]
        print(f"  agent_discovery_latency avg={ad['avg_latency']*1000:8.1f}ms  "
              f"median={ad['median_latency']*1000:8.1f}ms  "
              f"p95={ad['p95_latency']*1000:8.1f}ms  "
              f"stddev={ad['stddev_latency']*1000:8.1f}ms")
        print(f"  mcp_fetch_latency       avg={mf['avg_latency']*1000:8.1f}ms  "
              f"median={mf['median_latency']*1000:8.1f}ms  "
              f"p95={mf['p95_latency']*1000:8.1f}ms  "
              f"stddev={mf['stddev_latency']*1000:8.1f}ms")
        print(f"  task_delegation_latency avg={td['avg_latency']*1000:8.1f}ms  "
              f"median={td['median_latency']*1000:8.1f}ms  "
              f"p95={td['p95_latency']*1000:8.1f}ms  "
              f"stddev={td['stddev_latency']*1000:8.1f}ms")
        print(f"  simple  n={sm['count']:3}  avg={sm['avg_latency']*1000:7.1f}ms  p95={sm['p95_latency']*1000:7.1f}ms")
        print(f"  complex n={cx['count']:3}  avg={cx['avg_latency']*1000:7.1f}ms  p95={cx['p95_latency']*1000:7.1f}ms")
        print(f"  r(complexity, latency) = {s['correlation_complexity_vs_latency']:+.3f}")

    if ov:
        print("\nMCP OVERHEAD (with_mcp vs without_mcp baseline):")
        print(f"  absolute: {ov['absolute_overhead_seconds']*1000:+.1f} ms")
        print(f"  relative: {ov['relative_overhead_percent']:+.1f}%")
        print(f"  of which discovery: {ov['avg_discovery_seconds']*1000:.1f} ms avg")
        print(f"  of which mcp fetch: {ov['avg_mcp_fetch_seconds']*1000:.1f} ms avg")

    print(f"\nResults written to: {RESULTS_PATH}")


def _parse_n(value):
    if value.lower() in ("all", "0"):
        return 0
    return int(value)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=_parse_n, default=30,
                   help="emails per mode (default 30, 'all' or 0 = whole dataset)")
    p.add_argument("--shuffle", action="store_true")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()
    asyncio.run(main(args.n, args.shuffle, args.seed))
