"""
Build the Results figures from the committed result files.

Usage:  python3 scripts/make_figures.py          (run from the repo root)
Output: figures/fig1_recall_slope.{png,pdf}
        figures/fig2_percwe_heatmap.{png,pdf}
        figures/fig3_unique_contribution.{png,pdf}
"""
import ast
import csv
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np

SUMMARY_DIR = "results/summaries"
OUT_DIR = "figures"

# arm key in the filenames
ARMS = [("deepseek-v3", "DeepSeek-V3"),
        ("gpt-sol-6-1", "GPT-Sol 6.1"),
        ("claude-opus-5-5", "Claude Opus 5.5")]
# tool key in the filenames -> label, in the order they appear in the figures
TOOLS = [("Semgrep", "Semgrep"), ("Bearer", "Bearer"), ("Dlint", "Dlint"),
         ("Codeql", "CodeQL"), ("Bandit", "Bandit"), ("DevSkim", "DevSkim")]
CWES = ["22", "77", "79", "89", "94", "502"]

# --- styling -----------------------------------------------------------
INK, INK2, GRID, BASE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
BLUE_RAMP = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1",
             "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "text.color": INK, "xtick.color": INK2, "ytick.color": INK2,
    "figure.facecolor": "white", "axes.facecolor": "white",
    "savefig.facecolor": "white", "font.size": 9,
})


# --- data loading ------------------------------------------------------
def load_summary():
    """recall[(arm, tool)] = percent ; tp[(arm, tool, cwe)] = count"""
    path = os.path.join(SUMMARY_DIR, "summary_by_cwe.csv")
    recall, tp = {}, {}
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            arm, tool, cwe = row["arm"], row["tool"], row["cwe"]
            if cwe == "ALL":
                recall[(arm, tool)] = float(row["recall"]) * 100
            else:
                tp[(arm, tool, cwe)] = int(row["tp"])
    return recall, tp


def load_true_positives():
    """tps[(arm, tool)] = set of case ids, read from the saved evaluate output."""
    tps = {}
    for arm, _ in ARMS:
        for tool, _ in TOOLS:
            path = os.path.join(SUMMARY_DIR, f"{arm}_{tool}.txt")
            text = open(path, errors="ignore").read()
            m = re.search(r"^TP: (\[.*?\])\s*$", text, re.M | re.S)
            tps[(arm, tool)] = set(ast.literal_eval(m.group(1))) if m else set()
    return tps

def spread(pairs, gap):
    """Push label positions apart so none overlap. pairs = [(name, y)]."""
    ordered = sorted(pairs, key=lambda p: p[1])
    ys = [y for _, y in ordered]
    for i in range(1, len(ys)):
        if ys[i] - ys[i - 1] < gap:
            ys[i] = ys[i - 1] + gap
    return {ordered[i][0]: ys[i] for i in range(len(ordered))}


def save(fig, name):
    os.makedirs(OUT_DIR, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT_DIR, f"{name}.{ext}"),
                    dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {OUT_DIR}/{name}.png and .pdf")

# --- Figure 1: recall across generators --------------------------------
def figure1(recall):
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    x = [0, 1, 2]
    series = {label: [recall[(arm, key)] for arm, _ in ARMS]
              for key, label in TOOLS}
    left = spread([(t, v[0]) for t, v in series.items()], 3.4)
    right = spread([(t, v[2]) for t, v in series.items()], 3.4)

    for colour, (_, label) in zip(SERIES, TOOLS):
        v = series[label]
        ax.plot(x, v, color=colour, lw=2, marker="o", ms=6,
                markeredgecolor="white", markeredgewidth=1.2,
                zorder=3, clip_on=False)
        ax.annotate(f"{label}  {v[0]:.1f}", (0, left[label]),
                    xytext=(-10, 0), textcoords="offset points",
                    ha="right", va="center", fontsize=8.5,
                    color=INK, annotation_clip=False)
        ax.annotate(f"{v[2]:.1f}  {label}", (2, right[label]),
                    xytext=(10, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=8.5,
                    color=INK, annotation_clip=False)

    ax.set_xlim(-0.03, 2.03)
    ax.set_ylim(-3, 72)
    ax.set_xticks(x)
    ax.set_xticklabels([label for _, label in ARMS], fontsize=9.5)
    ax.set_yticks([])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.tick_params(length=0)
    ax.text(-0.03, 72, "Recall (%)", fontsize=8.5, color=INK2,
            ha="left", va="bottom")
    save(fig, "fig1_recall_slope")

# --- Figure 2: per-CWE coverage ----------------------------------------
def figure2(tp):
    cmap = LinearSegmentedColormap.from_list("blues", BLUE_RAMP)
    fig, axes = plt.subplots(1, 3, figsize=(9.2, 3.2), sharey=True)
    for ax, (arm, arm_label) in zip(axes, ARMS):
        grid = np.array([[tp[(arm, key, c)] for c in CWES]
                         for key, _ in TOOLS])
        ax.imshow(grid, cmap=cmap, vmin=0, vmax=20, aspect="auto")
        for i in range(len(TOOLS)):
            for j in range(len(CWES)):
                value = grid[i, j]
                ax.text(j, i, str(value), ha="center", va="center",
                        fontsize=8, color="white" if value >= 11 else INK)
        ax.set_xticks(range(len(CWES)))
        ax.set_xticklabels([f"CWE-{c}" for c in CWES],
                           fontsize=7.5, rotation=45, ha="right")
        ax.set_title(arm_label, fontsize=9.5, color=INK, pad=6)
        ax.set_xticks(np.arange(-.5, len(CWES), 1), minor=True)
        ax.set_yticks(np.arange(-.5, len(TOOLS), 1), minor=True)
        ax.grid(which="minor", color="white", lw=2)
        ax.tick_params(which="both", length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
    axes[0].set_yticks(range(len(TOOLS)))
    axes[0].set_yticklabels([label for _, label in TOOLS],
                            fontsize=8.5, color=INK)
    fig.text(0.5, -0.04, "True positives out of 20 per weakness class",
             ha="center", fontsize=8.5, color=INK2)
    fig.tight_layout()
    save(fig, "fig2_percwe_heatmap")

# --- Figure 3: unique contribution -------------------------------------
def figure3(tps):
    unique = {}
    for key, label in TOOLS:
        counts = []
        for arm, _ in ARMS:
            others = set().union(*[tps[(arm, k)] for k, _ in TOOLS if k != key])
            counts.append(len(tps[(arm, key)] - others))
        unique[label] = counts

    fig, ax = plt.subplots(figsize=(6.8, 3.3))
    names = [label for _, label in TOOLS]
    idx = np.arange(len(names))
    width = 0.26
    for k, (_, arm_label) in enumerate(ARMS):
        values = [unique[n][k] for n in names]
        bars = ax.bar(idx + (k - 1) * width, values, width=width - 0.02,
                      color=SERIES[k], label=arm_label,
                      edgecolor="white", linewidth=1.2, zorder=3)
        for bar, value in zip(bars, values):
            if value:
                ax.text(bar.get_x() + bar.get_width() / 2, value + 0.4,
                        str(value), ha="center", va="bottom",
                        fontsize=8, color=INK)

    ax.set_xticks(idx)
    ax.set_xticklabels(names, fontsize=9, color=INK)
    ax.set_ylabel("Uniquely detected cases", fontsize=9, color=INK2)
    ax.set_ylim(0, 21)
    ax.set_yticks([0, 5, 10, 15, 20])
    ax.yaxis.grid(True, color=GRID, lw=0.7)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(BASE)
    ax.tick_params(length=0)
    ax.legend(frameon=False, fontsize=8.5, ncol=3,
              loc="upper center", bbox_to_anchor=(0.5, 1.16))
    save(fig, "fig3_unique_contribution")


def main():
    if not os.path.isdir(SUMMARY_DIR):
        raise SystemExit(f"{SUMMARY_DIR} not found — run this from the repo root.")
    recall, tp = load_summary()
    tps = load_true_positives()
    print("Building figures...")
    figure1(recall)
    figure2(tp)
    figure3(tps)
    print("Done.")


if __name__ == "__main__":
    main()