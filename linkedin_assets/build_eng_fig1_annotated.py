"""
Build eng_fig1_annotated.png — optimization arc with two-wall annotations.
Run from linkedin_assets/:  python3 build_eng_fig1_annotated.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch
import numpy as np

# ── Data ──────────────────────────────────────────────────────────────────────

# All iterations in order, with merged status
iterations = [
    # (label,  speedup, merged)
    ("opt001", 0.089,  True),
    ("opt003", 0.855,  True),
    ("opt004", 1.24,   True),
    ("opt005", 0.52,   True),   # regression — UVM stepping stone
    ("opt006", 1.42,   True),
    ("opt007", 1.93,   True),
    ("opt008", 2.00,   True),
    ("opt011", 2.107,  True),   # peak merged
    ("opt012", 1.614,  False),  # not merged
    ("opt013", 1.382,  False),  # not merged
    ("opt015", 1.655,  False),  # not merged
]

labels  = [x[0] for x in iterations]
speedup = [x[1] for x in iterations]
merged  = [x[2] for x in iterations]
xs      = list(range(len(iterations)))

# ── Style ─────────────────────────────────────────────────────────────────────

BLUE_DARK   = "#1a3a5c"
BLUE_MID    = "#2d6a9f"
GREEN_OK    = "#2ecc71"
GREEN_DARK  = "#1a7a44"
RED_FAIL    = "#e74c3c"
ORANGE      = "#e67e22"
GOLD        = "#f1c40f"
GREY_LIGHT  = "#ecf0f1"
GREY_MID    = "#bdc3c7"
WHITE       = "#ffffff"
BG          = "#fafafa"

fig, ax = plt.subplots(figsize=(13, 6.5))
fig.patch.set_facecolor(BG)
ax.set_facecolor(BG)

# ── Phase background shading ──────────────────────────────────────────────────

# Phase 1: easy wins (opt001–opt008, indices 0–6)
ax.axvspan(-0.5, 6.5, alpha=0.10, color="#2ecc71", zorder=0)

# Phase 2: peak + plateau (opt011, index 7)
ax.axvspan(6.5, 7.5, alpha=0.12, color=GOLD, zorder=0)

# Phase 3: two walls (opt012–opt015, indices 8–10)
ax.axvspan(7.5, 10.5, alpha=0.10, color=RED_FAIL, zorder=0)

# CPU parity line
ax.axhline(1.0, color=GREY_MID, linewidth=1.2, linestyle="--", zorder=1,
           label="CPU parity (1.0×)")

# ── Plot trajectory line (merged only, connected) ───────────────────────────

merged_xs = [x for x, m in zip(xs, merged) if m]
merged_ys = [y for y, m in zip(speedup, merged) if m]
ax.plot(merged_xs, merged_ys, "-", color=BLUE_MID, linewidth=2.2,
        zorder=3, alpha=0.7)

# ── Plot points ───────────────────────────────────────────────────────────────

for x, y, m, lbl in zip(xs, speedup, merged, labels):
    if m:
        color  = GREEN_DARK if y >= 1.0 else RED_FAIL
        marker = "o"
        ms     = 10
        zorder = 5
    else:
        color  = RED_FAIL
        marker = "X"
        ms     = 11
        zorder = 5
    ax.plot(x, y, marker=marker, color=color, markersize=ms,
            markeredgecolor=WHITE, markeredgewidth=1.5, zorder=zorder)

# Peak marker
peak_x, peak_y = 7, 2.107
ax.plot(peak_x, peak_y, "*", color=GOLD, markersize=20,
        markeredgecolor=BLUE_DARK, markeredgewidth=1.2, zorder=6)
ax.annotate("Best: 2.107×\n(opt011 merged)", xy=(peak_x, peak_y),
            xytext=(peak_x - 1.6, peak_y + 0.28),
            fontsize=9.5, color=BLUE_DARK, fontweight="bold",
            arrowprops=dict(arrowstyle="->", color=BLUE_DARK, lw=1.3),
            zorder=7)

# ── Phase labels ──────────────────────────────────────────────────────────────

ax.text(3.0, 2.80, "Phase 1 — Easy wins", fontsize=10.5, color=GREEN_DARK,
        fontweight="bold", ha="center", va="center", zorder=8)
ax.text(3.0, 2.60, "Agents abstracting GPU details:\nmemory layout · coalescing · sync",
        fontsize=8.5, color="#1a5c33", ha="center", va="center", zorder=8,
        linespacing=1.4)

ax.text(7.0, -0.16, "Peak\n2.107×", fontsize=8, color="#8a7000",
        ha="center", va="center", zorder=8, fontstyle="italic")

# opt005 dip note
ax.annotate("UVM\nstepping stone", xy=(3, 0.52), xytext=(1.3, 0.20),
            fontsize=7.5, color="#666666", ha="center",
            arrowprops=dict(arrowstyle="->", color="#aaaaaa", lw=1.0),
            zorder=7)

# ── Failure zone header ───────────────────────────────────────────────────────

ax.text(9.0, 2.92, "Proposals grow more ambitious — failure rate climbs",
        fontsize=9, color="#8b0000", ha="center", va="center",
        fontweight="bold", zorder=8)

# ── Wall 1 annotation — lower right ──────────────────────────────────────────

ax.annotate(
    "Wall 1 — Hardware architecture\nExtension interface expects CPU-resident\nfields. Kernels reach 2% of runtime at 500³.",
    xy=(9.6, 1.382), xytext=(7.35, -0.22),
    fontsize=8.5, color=RED_FAIL, fontweight="bold",
    ha="left", va="bottom",
    arrowprops=dict(arrowstyle="->", color=RED_FAIL, lw=1.4,
                    connectionstyle="arc3,rad=-0.15"),
    bbox=dict(boxstyle="round,pad=0.38", facecolor=WHITE,
              edgecolor=RED_FAIL, alpha=0.95),
    zorder=9
)

# ── Wall 2 annotation — upper inside failure zone ─────────────────────────────

ax.annotate(
    "Wall 2 — Agent comprehension ceiling\nSimple scoped changes: ✓\nComplex architecture rewrites: ✗",
    xy=(8.05, 1.614), xytext=(8.9, 2.30),
    fontsize=8.5, color=ORANGE, fontweight="bold",
    ha="center", va="top",
    arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.4,
                    connectionstyle="arc3,rad=0.20"),
    bbox=dict(boxstyle="round,pad=0.38", facecolor=WHITE,
              edgecolor=ORANGE, alpha=0.95),
    zorder=9
)

# ── Axes formatting ───────────────────────────────────────────────────────────

ax.set_xlim(-0.6, 10.6)
ax.set_ylim(-0.28, 3.05)
ax.set_xticks(xs)
ax.set_xticklabels(labels, fontsize=9, rotation=30, ha="right")
ax.set_ylabel("Speedup vs 4-core CPU (100³ grid, 1000 steps)", fontsize=10,
              color=BLUE_DARK)
ax.set_xlabel("Optimization iteration", fontsize=10, color=BLUE_DARK)
ax.tick_params(colors=BLUE_DARK)
for spine in ax.spines.values():
    spine.set_color(GREY_MID)

ax.set_title("Agentic CUDA Optimization — The Two-Wall Arc",
             fontsize=14, color=BLUE_DARK, fontweight="bold", pad=14)

# ── Legend ────────────────────────────────────────────────────────────────────

legend_handles = [
    mpatches.Patch(facecolor="#2ecc7144", edgecolor=GREEN_DARK, label="Merged — easy win phase"),
    mpatches.Patch(facecolor=GOLD+"33",   edgecolor="#8a7000",  label="Peak merged result"),
    mpatches.Patch(facecolor=RED_FAIL+"22", edgecolor=RED_FAIL, label="Not merged — both walls"),
    plt.Line2D([0],[0], linestyle="--", color=GREY_MID, label="CPU parity (1.0×)"),
    plt.Line2D([0],[0], marker="o", color="w", markerfacecolor=GREEN_DARK,
               markeredgecolor=WHITE, markersize=9, label="Merged iteration"),
    plt.Line2D([0],[0], marker="X", color="w", markerfacecolor=RED_FAIL,
               markeredgecolor=WHITE, markersize=9, label="Not merged (regression)"),
]
ax.legend(handles=legend_handles, loc="upper left", fontsize=8.5,
          framealpha=0.92, edgecolor=GREY_MID)

plt.tight_layout()
out = "eng_fig1_annotated.png"
plt.savefig(out, dpi=150, bbox_inches="tight", facecolor=BG)
print(f"Saved {out}")
