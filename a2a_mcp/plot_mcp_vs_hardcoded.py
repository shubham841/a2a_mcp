"""
Generate graphs for MCP vs Hardcoded experiment results.
Usage: python plot_mcp_vs_hardcoded.py [--results experiment_mcp_vs_hardcoded_results.json]
"""

import json
import argparse
import os
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

RESULTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "experiment_mcp_vs_hardcoded_results.json")
OUT_FILE     = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_vs_hardcoded_graphs.png")

COLORS = {
    "without_mcp": "#4CAF50",
    "with_mcp":    "#2196F3",
    "simple":      "#FF9800",
    "complex":     "#9C27B0",
    "overhead":    "#F44336",
}
LABELS = {"without_mcp": "Without MCP\n(Hardcoded)", "with_mcp": "With MCP"}


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ── Chart 1: Side-by-side bar — avg / median / p95 total latency ──────────────
def chart_latency_comparison(ax, modes):
    metrics  = ["avg", "median", "p95"]
    x        = np.arange(len(metrics))
    width    = 0.35

    wout = [modes["without_mcp"]["total_latency_ms"][m] for m in metrics]
    with_ = [modes["with_mcp"]["total_latency_ms"][m]   for m in metrics]

    bars1 = ax.bar(x - width/2, wout,  width, label="Without MCP", color=COLORS["without_mcp"], alpha=0.85)
    bars2 = ax.bar(x + width/2, with_, width, label="With MCP",    color=COLORS["with_mcp"],    alpha=0.85)

    for bar in bars1:
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 8,
                f"{bar.get_height():.0f}", ha="center", va="bottom", fontsize=8)
    for bar in bars2:
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 8,
                f"{bar.get_height():.0f}", ha="center", va="bottom", fontsize=8)

    ax.set_xticks(x)
    ax.set_xticklabels(["Avg", "Median", "P95"])
    ax.set_ylabel("Latency (ms)")
    ax.set_title("Total Latency — MCP vs Hardcoded", fontweight="bold")
    ax.legend(fontsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    ax.set_ylim(0, max(with_) * 1.2)


# ── Chart 2: Grouped bar — simple vs complex latency for each mode ────────────
def chart_complexity_breakdown(ax, modes):
    x     = np.arange(2)   # without_mcp, with_mcp
    width = 0.35

    simple  = [modes[m]["by_complexity_ms"]["simple"]["avg"]  for m in ["without_mcp", "with_mcp"]]
    complex_ = [modes[m]["by_complexity_ms"]["complex"]["avg"] for m in ["without_mcp", "with_mcp"]]

    bars1 = ax.bar(x - width/2, simple,   width, label="Simple emails",  color=COLORS["simple"],  alpha=0.85)
    bars2 = ax.bar(x + width/2, complex_, width, label="Complex emails", color=COLORS["complex"], alpha=0.85)

    for bar in list(bars1) + list(bars2):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 5,
                f"{bar.get_height():.0f}", ha="center", va="bottom", fontsize=8)

    ax.set_xticks(x)
    ax.set_xticklabels(["Without MCP", "With MCP"])
    ax.set_ylabel("Avg Total Latency (ms)")
    ax.set_title("Simple vs Complex Email Latency", fontweight="bold")
    ax.legend(fontsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.5)
    all_vals = simple + complex_
    ax.set_ylim(0, max(all_vals) * 1.2)


# ── Chart 3: Waterfall — where MCP overhead comes from ───────────────────────
def chart_overhead_waterfall(ax, modes, headline):
    wout_total   = modes["without_mcp"]["total_latency_ms"]["avg"]
    with_total   = modes["with_mcp"]["total_latency_ms"]["avg"]
    discovery    = modes["with_mcp"]["agent_discovery_latency_ms"]["avg"]
    task_wout    = modes["without_mcp"]["task_delegation_latency_ms"]["avg"]
    task_with    = modes["with_mcp"]["task_delegation_latency_ms"]["avg"]
    overhead     = headline["mcp_overhead_ms"]

    categories = [
        "Hardcoded\nTotal",
        "Task\nDelegation\nDelta",
        "Discovery\nOverhead",
        "MCP Mode\nTotal",
    ]

    task_delta = task_with - task_wout

    # waterfall values: start, delta (positive = stacked up, negative = down)
    bottoms = [0,            wout_total,  wout_total + task_delta,  0]
    heights = [wout_total,   task_delta,  discovery,                with_total]
    bar_colors = [COLORS["without_mcp"], COLORS["overhead"], COLORS["with_mcp"], COLORS["with_mcp"]]

    for i, (b, h, c, cat) in enumerate(zip(bottoms, heights, bar_colors, categories)):
        if i in (0, 3):
            ax.bar(i, h, bottom=0, color=c, alpha=0.85, width=0.5)
            ax.text(i, h + 5, f"{h:.0f} ms", ha="center", va="bottom", fontsize=9, fontweight="bold")
        else:
            ax.bar(i, h, bottom=b, color=c, alpha=0.75, width=0.5)
            sign = "+" if h >= 0 else ""
            ax.text(i, b + h/2, f"{sign}{h:.0f} ms", ha="center", va="center", fontsize=8, color="white", fontweight="bold")

    ax.set_xticks(range(4))
    ax.set_xticklabels(categories, fontsize=9)
    ax.set_ylabel("Latency (ms)")
    ax.set_title(f"MCP Overhead Breakdown\n(+{overhead:.0f} ms = +{headline['mcp_overhead_percent']:.1f}%)", fontweight="bold")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_ylim(0, with_total * 1.25)


# ── Chart 4: Box-plot style stats (min/median/p95/max) per mode ───────────────
def chart_distribution(ax, modes):
    for i, mode in enumerate(["without_mcp", "with_mcp"]):
        stats = modes[mode]["total_latency_ms"]
        mn, med, p95, mx = stats["min"], stats["median"], stats["p95"], stats["max"]
        avg    = stats["avg"]
        stddev = stats["stddev"]
        color  = COLORS[mode]
        label  = LABELS[mode].replace("\n", " ")

        ax.plot([i, i], [mn, mx],   color=color, linewidth=2, zorder=1)
        ax.plot([i-0.2, i+0.2], [mn, mn],  color=color, linewidth=2)
        ax.plot([i-0.2, i+0.2], [mx, mx],  color=color, linewidth=2)
        ax.plot([i-0.3, i+0.3], [med, med], color=color, linewidth=3, zorder=2, label=f"{label}\nmedian={med:.0f} ms")
        ax.scatter(i, avg, marker="D", color=color, s=60, zorder=3)
        ax.plot([i-0.2, i+0.2], [p95, p95], color=color, linewidth=2, linestyle="--")

        ax.text(i + 0.33, mn,  f"min {mn:.0f}",   va="center", fontsize=7.5, color=color)
        ax.text(i + 0.33, med, f"med {med:.0f}",  va="center", fontsize=7.5, color=color)
        ax.text(i + 0.33, p95, f"p95 {p95:.0f}",  va="center", fontsize=7.5, color=color)
        ax.text(i + 0.33, mx,  f"max {mx:.0f}",   va="center", fontsize=7.5, color=color)
        ax.text(i,        avg + 20, f"avg {avg:.0f}", ha="center", fontsize=7.5, color=color)

    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Without MCP\n(Hardcoded)", "With MCP"], fontsize=10)
    ax.set_ylabel("Total Latency (ms)")
    ax.set_title("Latency Distribution\n(min / median / avg◆ / p95-- / max)", fontweight="bold")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_xlim(-0.6, 1.9)


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default=RESULTS_FILE)
    parser.add_argument("--out",     default=OUT_FILE)
    args = parser.parse_args()

    data     = load(args.results)
    modes    = data["modes"]
    headline = data["headline"]

    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    fig.suptitle(
        "MCP vs Hardcoded Routing — Experiment Results\n"
        f"n={data['config']['n_emails_per_mode']} emails  |  "
        f"simple={data['category_mix']['simple']}  complex={data['category_mix']['complex']}",
        fontsize=13, fontweight="bold"
    )

    chart_latency_comparison(axes[0][0], modes)
    chart_complexity_breakdown(axes[0][1], modes)
    chart_overhead_waterfall(axes[1][0], modes, headline)
    chart_distribution(axes[1][1], modes)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(args.out, dpi=150, bbox_inches="tight")
    print(f"Graph saved → {args.out}")
    plt.show()


if __name__ == "__main__":
    main()
