"""
Build eng_header.png — 1200x628 LinkedIn article header for the engineering piece.
Dark background with large bold stat, simplified kernel/overhead area chart as texture.
Run from linkedin_assets/:  python3 build_eng_header.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

DPI    = 150
W_IN   = 1200 / DPI   # 8.0 inches
H_IN   = 628  / DPI   # 4.19 inches

DARK_BG   = "#0d1b2a"
NAVY      = "#1a3a5c"
BLUE      = "#2d6a9f"
BLUE_LT   = "#4a9eda"
GREEN     = "#2ecc71"
GREEN_DRK = "#1a7a44"
TEAL      = "#1abc9c"
GREY      = "#5a6a7a"
WHITE     = "#ffffff"
CREAM     = "#e8f0f8"

fig, ax = plt.subplots(figsize=(W_IN, H_IN))
fig.patch.set_facecolor(DARK_BG)
ax.set_facecolor(DARK_BG)
ax.set_xlim(0, 12)
ax.set_ylim(0, 4.19)
ax.axis("off")

# ── Background area chart (simplified kernel fraction story) ─────────────────
# X axis: grid size 100→500
x = np.linspace(0, 5.5, 300)  # spans right half of figure

# Kernel fraction curve (green) — starts high, drops to near zero
kernel = 0.26 * np.exp(-0.85 * x) + 0.02
# Overhead (grey) — complement
overhead = 1.0 - kernel

# Scale to figure y space (0.2 to 3.8)
ymin, ymax = 0.1, 3.9
chart_x = x + 6.4  # right-aligned

# Fill overhead (grey, large)
ax.fill_between(chart_x, ymin, ymin + (ymax - ymin) * (kernel + overhead),
                color="#1a2a3a", alpha=0.9, zorder=1)

# Fill kernel (green glow)
ax.fill_between(chart_x, ymin,
                ymin + (ymax - ymin) * kernel,
                color=GREEN_DRK, alpha=0.55, zorder=2)

# Kernel line
ax.plot(chart_x, ymin + (ymax - ymin) * kernel,
        color=GREEN, linewidth=1.8, alpha=0.7, zorder=3)

# Subtle grid lines
for yv in [0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5]:
    ax.axhline(yv, color="#1a2a3a", linewidth=0.5, alpha=0.4, zorder=0)

# Annotation: "2%" at the right end of the chart
ax.text(11.7, ymin + (ymax - ymin) * 0.02 + 0.25,
        "2%\nkernels", ha="right", va="bottom",
        fontsize=7.5, color=GREEN, alpha=0.8, zorder=5)
ax.text(11.7, ymin + (ymax - ymin) * 0.60,
        "98%\noverhead", ha="right", va="center",
        fontsize=7.5, color="#3a6a8a", alpha=0.7, zorder=5)

# Axis label (bottom of chart)
ax.text(9.0, 0.02, "100³          →          500³  grid size",
        ha="center", va="bottom", fontsize=7, color=GREY, alpha=0.7, zorder=5)

# ── Left panel: text content ──────────────────────────────────────────────────

# Thin vertical separator
ax.axvline(6.2, color=BLUE, linewidth=1.0, alpha=0.3, zorder=4)

# Tag line (small, top)
ax.text(0.4, 3.75,
        "AGENTIC ENGINEERING  ·  CUDA OPTIMIZATION  ·  LOCAL OPTIMA",
        ha="left", va="center", fontsize=6.5, color=BLUE_LT,
        alpha=0.8, zorder=5, fontfamily="monospace")

# Main stat
ax.text(0.4, 3.00, "2%",
        ha="left", va="center", fontsize=62, color=WHITE,
        fontweight="bold", zorder=5, alpha=0.97)

# Unit label next to stat
ax.text(2.55, 3.15, "of runtime",
        ha="left", va="center", fontsize=13, color=CREAM,
        fontweight="bold", zorder=5)
ax.text(2.55, 2.80, "was doing",
        ha="left", va="center", fontsize=13, color=CREAM,
        fontweight="bold", zorder=5)
ax.text(2.55, 2.45, "useful work",
        ha="left", va="center", fontsize=13, color=CREAM,
        fontweight="bold", zorder=5)

# Green accent line
ax.plot([0.4, 5.8], [2.18, 2.18], color=GREEN, linewidth=1.8,
        alpha=0.6, zorder=5)

# Subtitle
ax.text(0.4, 1.78,
        "What an agentic optimization loop found —",
        ha="left", va="center", fontsize=11, color=CREAM,
        alpha=0.85, zorder=5)
ax.text(0.4, 1.42,
        "and where it stopped.",
        ha="left", va="center", fontsize=11, color=CREAM,
        alpha=0.85, zorder=5)

# Second accent line
ax.plot([0.4, 5.8], [1.12, 1.12], color=BLUE, linewidth=0.8,
        alpha=0.4, zorder=5)

# Supporting detail
ax.text(0.4, 0.78,
        "GPU kernels: fast.  Application interface: not designed for GPU.",
        ha="left", va="center", fontsize=8.5, color=BLUE_LT,
        alpha=0.75, zorder=5)

ax.text(0.4, 0.50,
        "Agentic optimization: found the local best point.",
        ha="left", va="center", fontsize=8.5, color=BLUE_LT,
        alpha=0.75, zorder=5)

ax.text(0.4, 0.22,
        "Architecture: still a human decision.",
        ha="left", va="center", fontsize=8.5, color=GREEN,
        alpha=0.85, fontweight="bold", zorder=5)

plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
out = "eng_header.png"
plt.savefig(out, dpi=DPI, bbox_inches="tight", facecolor=DARK_BG, pad_inches=0)
print(f"Saved {out}  ({W_IN*DPI:.0f}×{H_IN*DPI:.0f}px)")
