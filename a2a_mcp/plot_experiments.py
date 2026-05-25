"""
Generate one representative graph per experiment and save as PNG.

Outputs:
    graph_complexity.png        — simple vs complex latency (avg / median / p95)
    graph_mcp_vs_hardcoded.png  — MCP dynamic routing vs hardcoded routing
    graph_scalability.png       — latency breakdown as agent count grows
"""

import json
import os
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

BASE = os.path.dirname(os.path.abspath(__file__))

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
})

BLUE   = "#4C72B0"
ORANGE = "#DD8452"
GREEN  = "#2ca02c"
RED    = "#d62728"
PURPLE = "#9467bd"
BROWN  = "#8c564b"

W = 0.35  # bar width


# ── helpers ──────────────────────────────────────────────────────────────────

def load(fname):
    with open(os.path.join(BASE, fname), encoding="utf-8") as f:
        return json.load(f)

def bar_labels(ax, bars, fmt="{:.1f}"):
    for bar in bars:
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            h + ax.get_ylim()[1] * 0.01,
            fmt.format(h),
            ha="center", va="bottom", fontsize=9,
        )


# ── GRAPH 1: Complexity ───────────────────────────────────────────────────────
# experiment_complexity_results1.json — 148 emails, full host-agent pipeline

c = load("experiment_complexity_results1.json")

metrics = ["avg_latency", "median_latency", "p95_latency"]
xlabels = ["Avg", "Median", "P95"]
x = np.arange(len(metrics))

simple_vals  = [c["simple"][m]  for m in metrics]
complex_vals = [c["complex"][m] for m in metrics]

fig1, ax1 = plt.subplots(figsize=(8, 5))
b1 = ax1.bar(x - W/2, simple_vals,  W, label=f"Simple  (n={c['simple']['count']})",  color=BLUE)
b2 = ax1.bar(x + W/2, complex_vals, W, label=f"Complex (n={c['complex']['count']})", color=ORANGE)

ax1.set_xticks(x)
ax1.set_xticklabels(xlabels)
ax1.set_ylabel("Latency (s)")
r = c["overall"]["correlation_complexity_latency"]
ax1.set_title(
    f"Experiment 1 — Does Email Complexity Affect Latency?\n"
    f"Pearson r = {r:.3f}  (|r| < 0.1 → no meaningful effect)"
)
ax1.legend()
bar_labels(ax1, b1)
bar_labels(ax1, b2)
fig1.tight_layout()
out1 = os.path.join(BASE, "graph_complexity.png")
fig1.savefig(out1, dpi=150)
print(f"Saved  {out1}")


# ── GRAPH 2: MCP vs Hardcoded ─────────────────────────────────────────────────

m = load("experiment_mcp_vs_hardcoded_results.json")
modes   = m["modes"]
keys    = ["avg", "median", "p95"]
xlabels = ["Avg", "Median", "P95"]
x = np.arange(len(keys))

without = [modes["without_mcp"]["total_latency_ms"][k] for k in keys]
with_m  = [modes["with_mcp"]["total_latency_ms"][k]    for k in keys]

fig2, ax2 = plt.subplots(figsize=(8, 5))
b3 = ax2.bar(x - W/2, without, W, label="Without MCP (hardcoded)", color=BLUE)
b4 = ax2.bar(x + W/2, with_m,  W, label="With MCP (dynamic)",      color=ORANGE)

ax2.set_xticks(x)
ax2.set_xticklabels(xlabels)
ax2.set_ylabel("Total Latency (ms)")
oh_ms  = m["headline"]["mcp_overhead_ms"]
oh_pct = m["headline"]["mcp_overhead_percent"]
ax2.set_title(
    f"Experiment 2 — MCP Dynamic Routing vs Hardcoded\n"
    f"MCP overhead: +{oh_ms:.0f} ms (+{oh_pct:.1f}%)  |  both n=198"
)
ax2.legend()
bar_labels(ax2, b3, fmt="{:.0f}")
bar_labels(ax2, b4, fmt="{:.0f}")
fig2.tight_layout()
out2 = os.path.join(BASE, "graph_mcp_vs_hardcoded.png")
fig2.savefig(out2, dpi=150)
print(f"Saved  {out2}")


# ── GRAPH 3: Scalability ──────────────────────────────────────────────────────

s = load("experiment_scalability_results.json")
trend   = s["scalability_trend"]
counts  = trend["agent_counts"]

series = [
    ("Total Latency",  trend["total_latency_ms_avg"],          "o-",  GREEN),
    ("MCP Fetch",      trend["mcp_fetch_latency_ms_avg"],       "s--", RED),
    ("Delegation",     trend["task_delegation_latency_ms_avg"], "^-",  PURPLE),
    ("Discovery",      trend["agent_discovery_latency_ms_avg"], "D:",  BROWN),
]

fig3, ax3 = plt.subplots(figsize=(8, 5))
for label, vals, style, color in series:
    ax3.plot(counts, vals, style, color=color, label=label, linewidth=2, markersize=8)
    for xv, yv in zip(counts, vals):
        ax3.annotate(
            f"{yv:.0f}",
            (xv, yv),
            textcoords="offset points",
            xytext=(0, 10),
            ha="center",
            fontsize=9,
        )

ax3.set_xticks(counts)
ax3.set_xlabel("Number of Registered Agents")
ax3.set_ylabel("Avg Latency (ms)")
ax3.set_title(
    "Experiment 3 — Scalability: Latency vs Agent Count\n"
    "MCP fetch scales linearly with N; delegation stays flat"
)
ax3.legend(loc="upper left")
fig3.tight_layout()
out3 = os.path.join(BASE, "graph_scalability.png")
fig3.savefig(out3, dpi=150)
print(f"Saved  {out3}")

plt.show()
