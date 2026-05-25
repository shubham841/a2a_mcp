"""
Generate line graph: Agent Count vs Latency from scalability results.
Usage: python plot_scalability.py [--results experiment_scalability_results.json]
"""

import json
import argparse
import os
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

RESULTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "experiment_scalability_results.json")


def load_results(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def extract_series(results: dict):
    by_count = results.get("by_agent_count", {})
    agent_counts, discovery, mcp_fetch, total = [], [], [], []
    for key in sorted(by_count.keys(), key=int):
        entry = by_count[key]
        agent_counts.append(int(key))
        discovery.append(entry["agent_discovery_latency_ms"]["avg"])
        mcp_fetch.append(entry["mcp_fetch_latency_ms"]["avg"])
        total.append(entry["total_latency_ms"]["avg"])
    return agent_counts, discovery, mcp_fetch, total


def plot(agent_counts, discovery, mcp_fetch, total, out_path: str):
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("A2A Pipeline Scalability: Agent Count vs Latency", fontsize=14, fontweight="bold", y=1.01)

    # ── Left: all three lines on one chart (log Y for readability) ──
    ax1 = axes[0]
    ax1.plot(agent_counts, discovery, marker="o", linewidth=2, label="Agent Discovery Latency", color="#2196F3")
    ax1.plot(agent_counts, mcp_fetch, marker="s", linewidth=2, label="MCP Fetch Latency", color="#FF5722")
    ax1.plot(agent_counts, total, marker="^", linewidth=2, label="Task Total Latency", color="#4CAF50")

    ax1.set_yscale("log")
    ax1.set_xlabel("Number of Agents", fontsize=11)
    ax1.set_ylabel("Latency (ms, log scale)", fontsize=11)
    ax1.set_title("All Metrics — Log Scale", fontsize=11)
    ax1.set_xticks(agent_counts)
    ax1.legend(fontsize=9)
    ax1.grid(True, which="both", linestyle="--", alpha=0.5)
    ax1.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:,.0f} ms"))

    # annotate each point
    for x, y in zip(agent_counts, discovery):
        ax1.annotate(f"{y:.0f}", (x, y), textcoords="offset points", xytext=(6, 4), fontsize=8, color="#2196F3")
    for x, y in zip(agent_counts, mcp_fetch):
        ax1.annotate(f"{y:.0f}", (x, y), textcoords="offset points", xytext=(6, 4), fontsize=8, color="#FF5722")
    for x, y in zip(agent_counts, total):
        ax1.annotate(f"{y:.0f}", (x, y), textcoords="offset points", xytext=(6, -14), fontsize=8, color="#4CAF50")

    # ── Right: discovery + total on linear scale (omit MCP which dwarfs) ──
    ax2 = axes[1]
    ax2.plot(agent_counts, discovery, marker="o", linewidth=2, label="Agent Discovery Latency", color="#2196F3")
    ax2.plot(agent_counts, total, marker="^", linewidth=2, label="Task Total Latency", color="#4CAF50")

    ax2.set_xlabel("Number of Agents", fontsize=11)
    ax2.set_ylabel("Latency (ms)", fontsize=11)
    ax2.set_title("Discovery & Task Latency — Linear Scale\n(MCP fetch excluded to preserve scale)", fontsize=10)
    ax2.set_xticks(agent_counts)
    ax2.legend(fontsize=9)
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.yaxis.set_major_formatter(ticker.FuncFormatter(lambda x, _: f"{x:,.0f} ms"))

    for x, y in zip(agent_counts, discovery):
        ax2.annotate(f"{y:.0f} ms", (x, y), textcoords="offset points", xytext=(6, 4), fontsize=8, color="#2196F3")
    for x, y in zip(agent_counts, total):
        ax2.annotate(f"{y:.0f} ms", (x, y), textcoords="offset points", xytext=(6, -14), fontsize=8, color="#4CAF50")

    plt.tight_layout()
    plt.savefig(out_path, dpi=150, bbox_inches="tight")
    print(f"Graph saved → {out_path}")
    plt.show()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default=RESULTS_FILE)
    parser.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "scalability_graph.png"))
    args = parser.parse_args()

    results = load_results(args.results)
    agent_counts, discovery, mcp_fetch, total = extract_series(results)

    print("Loaded data:")
    print(f"  Agent counts:            {agent_counts}")
    print(f"  Discovery avg (ms):      {discovery}")
    print(f"  MCP Fetch avg (ms):      {mcp_fetch}")
    print(f"  Total Latency avg (ms):  {total}")

    plot(agent_counts, discovery, mcp_fetch, total, args.out)


if __name__ == "__main__":
    main()
