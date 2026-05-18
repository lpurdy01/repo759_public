"""
local_minimum_2d_wireframe.png
Run from linkedin_assets/:  python3 build_local_minimum_2d.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from matplotlib.patches import FancyBboxPatch

DPI  = 150
W_IN = 13.0
H_IN = 7.0

fig, ax = plt.subplots(figsize=(W_IN, H_IN))
fig.patch.set_facecolor("#f8f9fa")
ax.set_facecolor("#f8f9fa")
ax.set_xlim(0, 13)
ax.set_ylim(0, 7.0)
ax.axis("off")

wall_x = 7.0

# ── Landscape ──────────────────────────────────────────────────────────────────
# Left region:  Start A ~x=2.5, y~3.4 → local min x=5.0, y~2.0
# Right region: Start B ~x=7.6, y~5.8 → global min x=10.5, y~0.55
# Global min is dramatically lower than local min (0.55 vs 2.0)

xs = np.linspace(0.3, 12.8, 3000)

def g(x, cx, w, h):
    return h * np.exp(-((x - cx)**2) / (2 * w**2))

def landscape(x):
    left = (
        3.6
        + g(x, 1.2, 0.5, 0.6)      # hill left of start
        - g(x, 5.0, 0.45, 1.75)    # local min dip  → floor ~1.85
        + g(x, 3.5, 0.35, 0.35)    # small bump mid-path (makes path interesting)
        + g(x, 6.3, 0.30, 0.70)    # rise before wall
        + 0.10 * np.sin(8.0 * x)   # texture
    )
    right = (
        6.2
        - 0.72 * (x - 7.0)         # general downward slope
        + g(x, 8.2, 0.35, 0.55)    # bump before the big drop
        - g(x, 10.5, 0.55, 3.10)   # deep global min → floor ~0.7
        + g(x, 11.8, 0.50, 1.20)   # rise back up
        + 0.12 * np.sin(5.0 * (x - 7.0))
    )
    t = np.clip((x - 6.6) / 0.7, 0, 1)
    t_s = t * t * (3 - 2 * t)
    return (1 - t_s) * left + t_s * right

ys = np.clip(landscape(xs), 0.25, 6.8)

left_mask  = xs <= wall_x
right_mask = xs >= wall_x

ax.fill_between(xs[left_mask],  0.25, ys[left_mask],
                color="#c5dcf2", alpha=0.55, zorder=1)
ax.fill_between(xs[right_mask], 0.25, ys[right_mask],
                color="#c0ecd4", alpha=0.45, zorder=1)

ax.plot(xs[left_mask],  ys[left_mask],  color="#1a4f8a", lw=3.2, zorder=3)
ax.plot(xs[right_mask], ys[right_mask], color="#166b3e", lw=3.2, zorder=3,
        ls="--", alpha=0.90)

# ── Key point y values ─────────────────────────────────────────────────────────
def y_at(xv):
    return float(np.clip(landscape(np.array([xv])), 0.25, 6.8)[0])

start_a_x  = 2.50;  start_a_y  = y_at(start_a_x)
local_min_x = 5.00; local_min_y = y_at(local_min_x)
start_b_x  = 7.65;  start_b_y  = y_at(start_b_x)
global_min_x = 10.50; global_min_y = y_at(global_min_x)

print(f"Start A: ({start_a_x}, {start_a_y:.2f})")
print(f"Local min: ({local_min_x}, {local_min_y:.2f})")
print(f"Start B: ({start_b_x}, {start_b_y:.2f})")
print(f"Global min: ({global_min_x}, {global_min_y:.2f})")

# ── Path A: follows landscape surface from Start A to local min ────────────────
pa_xs = np.linspace(start_a_x, local_min_x, 300)
pa_ys = np.clip(landscape(pa_xs), 0.25, 6.8)

ax.plot(pa_xs, pa_ys, color="#d06010", lw=3.0, zorder=5, alpha=0.95)
# Direction arrow at 60% along path
idx_a = int(0.60 * len(pa_xs))
ax.annotate("", xy=(pa_xs[idx_a+6], pa_ys[idx_a+6]),
            xytext=(pa_xs[idx_a], pa_ys[idx_a]),
            arrowprops=dict(arrowstyle="-|>", color="#d06010", lw=2.2), zorder=7)

# ── Path B: follows landscape surface from Start B to global min ───────────────
pb_xs = np.linspace(start_b_x, global_min_x, 300)
pb_ys = np.clip(landscape(pb_xs), 0.25, 6.8)

ax.plot(pb_xs, pb_ys, color="#7030b0", lw=3.0, zorder=5,
        ls="--", alpha=0.92)
idx_b = int(0.55 * len(pb_xs))
ax.annotate("", xy=(pb_xs[idx_b+6], pb_ys[idx_b+6]),
            xytext=(pb_xs[idx_b], pb_ys[idx_b]),
            arrowprops=dict(arrowstyle="-|>", color="#7030b0", lw=2.2,
                            linestyle="dashed"), zorder=7)

# ── Markers ────────────────────────────────────────────────────────────────────
ax.scatter([start_a_x],   [start_a_y],   color="#d06010", s=110, zorder=8, marker="o")
ax.scatter([local_min_x], [local_min_y], color="#1a4f8a", s=110, zorder=8, marker="o")
ax.scatter([start_b_x],   [start_b_y],   color="#7030b0", s=120, zorder=8, marker="D")
ax.scatter([global_min_x],[global_min_y],color="#166b3e", s=180, zorder=8, marker="*")

# ── Architecture wall ──────────────────────────────────────────────────────────
ax.axvline(wall_x, color="#cc2222", lw=2.5, ls=":", alpha=0.80, zorder=4)

# ── LABELS — carefully placed to avoid overlaps ────────────────────────────────

# Title
ax.text(6.5, 6.78,
        "Local vs Global Optimum — Why the starting design space matters",
        ha="center", va="center", fontsize=13, color="#1a1a2e",
        fontweight="bold", zorder=5)

# Region headers — well above the landscape peaks
ax.text(3.3, 6.45, "Current architecture space",
        ha="center", va="center", fontsize=11, color="#1a4f8a",
        fontweight="bold", zorder=5)
ax.text(10.2, 6.45, "GPU-native architecture space",
        ha="center", va="center", fontsize=11, color="#166b3e",
        fontweight="bold", zorder=5)

# Architecture boundary label — above the wall, away from Start B
ax.text(wall_x - 0.12, 6.10, "Architecture\nboundary",
        ha="right", va="top", fontsize=10, color="#cc2222",
        fontweight="bold", zorder=6, multialignment="right")

# Start A — label below-left of the marker, annotation with arrow
ax.annotate("Start A\nExisting CUDA solver\n(looks like a reasonable\npoint to optimize)",
            xy=(start_a_x, start_a_y),
            xytext=(0.45, 5.40),
            fontsize=10, color="#d06010", fontweight="bold",
            ha="left", va="top", multialignment="left",
            arrowprops=dict(arrowstyle="-|>", color="#d06010",
                            lw=1.6, connectionstyle="arc3,rad=0.15"),
            zorder=9)

# Local min — label above-left of the valley, arrow points down-right
ax.annotate("Local optimum\n2.107× speedup\nAgentic search\nstopped here",
            xy=(local_min_x, local_min_y),
            xytext=(3.2, 4.20),
            fontsize=10, color="#1a4f8a", fontweight="bold",
            ha="center", va="bottom", multialignment="center",
            arrowprops=dict(arrowstyle="-|>", color="#1a4f8a",
                            lw=1.6, connectionstyle="arc3,rad=0.25"),
            zorder=9)

# Start B — label to the right of the marker, same height, arrow points left
ax.annotate("Start B — Build GPU-native\nfrom scratch\n(much higher start cost,\nbut different landscape)",
            xy=(start_b_x, start_b_y),
            xytext=(8.90, 5.55),
            fontsize=10, color="#7030b0", fontweight="bold",
            ha="left", va="top", multialignment="left",
            arrowprops=dict(arrowstyle="-|>", color="#7030b0",
                            lw=1.6, connectionstyle="arc3,rad=0.20"),
            zorder=9)

# Global min — label bottom-right, arrow points up-left to the star
ax.annotate("Global optimum\nGPU-native solver\nfrom scratch",
            xy=(global_min_x, global_min_y),
            xytext=(10.80, 1.60),
            fontsize=10, color="#166b3e", fontweight="bold",
            ha="left", va="bottom", multialignment="left",
            arrowprops=dict(arrowstyle="-|>", color="#166b3e",
                            lw=1.6, connectionstyle="arc3,rad=0.25"),
            zorder=9)

# Depth comparison bracket on far right
bx = 12.55
ax.annotate("", xy=(bx, global_min_y), xytext=(bx, local_min_y),
            arrowprops=dict(arrowstyle="<->", color="#888888", lw=1.4))
ax.text(bx + 0.12, (global_min_y + local_min_y) / 2.0,
        "much\nlower\nfloor",
        ha="left", va="center", fontsize=9, color="#555555", style="italic")

# ── LLM vs gradient descent callout ───────────────────────────────────────────
# Placed in lower left — below the left landscape which sits at ~2.0+ at its low point
box = FancyBboxPatch((0.30, 0.28), 6.20, 1.10,
                     boxstyle="round,pad=0.08",
                     linewidth=1.2, edgecolor="#9090cc",
                     facecolor="#ededfa", alpha=0.90, zorder=6)
ax.add_patch(box)
ax.text(3.40, 0.93,
        "Unlike gradient descent, agentic code optimization can reason about structure —",
        ha="center", va="center", fontsize=9.5, color="#2a2a4a",
        style="italic", zorder=7)
ax.text(3.40, 0.67,
        "propose hypotheses, test non-local changes, understand why the landscape is shaped this way.",
        ha="center", va="center", fontsize=9.5, color="#2a2a4a",
        style="italic", zorder=7)
ax.text(3.40, 0.41,
        "But even that capability is bounded by the design space it was given to search.",
        ha="center", va="center", fontsize=9.5, color="#2a2a4a",
        fontweight="bold", style="italic", zorder=7)

# ── Axes labels ────────────────────────────────────────────────────────────────
ax.text(6.5, 0.10, "Design space  →",
        ha="center", va="bottom", fontsize=10, color="#505050", style="italic")
ax.text(0.10, 4.0, "Cost\n(lower =\nfaster)",
        ha="center", va="center", fontsize=10, color="#505050",
        style="italic", rotation=90)

# ── Legend ─────────────────────────────────────────────────────────────────────
legend_items = [
    mpatches.Patch(color="#d06010",
                   label="Path A — agentic search on existing arch → local optimum"),
    mpatches.Patch(color="#7030b0",
                   label="Path B — GPU-native build from scratch → global optimum"),
    mpatches.Patch(color="#cc2222", alpha=0.8,
                   label="Architecture boundary (agents cannot cross)"),
]
ax.legend(handles=legend_items,
          bbox_to_anchor=(0.50, -0.03), loc="upper center",
          fontsize=9.5, framealpha=0.90, ncol=1)

plt.subplots_adjust(left=0.02, right=0.98, top=0.98, bottom=0.14)
out = "local_minimum_2d_wireframe.png"
plt.savefig(out, dpi=DPI, bbox_inches="tight", facecolor="#f8f9fa", pad_inches=0.12)
print(f"Saved {out}")
