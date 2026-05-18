"""
eng_header_v2.png — 1200x628 LinkedIn article header for the engineering piece.
Leads with the 2.107× achievement, shows the optimization arc, ends with ceiling story.
Run from linkedin_assets/:  python3 build_eng_header_v2.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

DPI   = 150
W_IN  = 1200 / DPI   # 8.0 in
H_IN  = 628  / DPI   # 4.187 in

DARK_BG   = "#0d1b2a"
NAVY      = "#1a3a5c"
BLUE      = "#2d6a9f"
BLUE_LT   = "#4a9eda"
GREEN     = "#2ecc71"
GREEN_DRK = "#1a7a44"
TEAL      = "#1abc9c"
GOLD      = "#f0c040"
GOLD_DRK  = "#a07010"
RED       = "#e05040"
GREY      = "#5a6a7a"
WHITE     = "#ffffff"
CREAM     = "#e8f0f8"

fig, ax = plt.subplots(figsize=(W_IN, H_IN))
fig.patch.set_facecolor(DARK_BG)
ax.set_facecolor(DARK_BG)
ax.set_xlim(-0.5, 12.5)
ax.set_ylim(0, 4.19)
ax.axis("off")

# ── Right panel: optimization arc trajectory ───────────────────────────────────
# Actual speedup data (100³ grid, ms/step bench)
iters = [
    ("opt001", 0.089),
    ("opt003", 0.853),
    ("opt004", 1.24),
    ("opt006", 1.42),
    ("opt007", 1.93),
    ("opt008", 2.00),
    ("opt011", 2.107),
]
xs_raw = list(range(len(iters)))
ys_raw = [v for _, v in iters]

# Map to figure coordinates: x from 6.4 to 11.7, y from 0.3 to 3.7
def mapx(i): return 6.5 + i * (5.0 / (len(iters) - 1))
def mapy(v): return 0.35 + (v / 2.4) * 3.2   # speedup 0→2.4 maps to y 0.35→3.55

xs = [mapx(i) for i in xs_raw]
ys = [mapy(v) for v in ys_raw]

# Shaded region under curve
ax.fill_between(xs, 0.35, ys, color=GREEN_DRK, alpha=0.25, zorder=1)

# 1× parity line
parity_y = mapy(1.0)
ax.plot([6.5, 11.8], [parity_y, parity_y],
        color=BLUE_LT, lw=0.8, ls="--", alpha=0.5, zorder=2)
ax.text(6.52, parity_y + 0.06, "1× (parity)",
        fontsize=6.5, color=BLUE_LT, alpha=0.6, zorder=3)

# Smooth trajectory curve
from scipy.interpolate import make_interp_spline
xs_np = np.array(xs)
ys_np = np.array(ys)
try:
    spl = make_interp_spline(xs_np, ys_np, k=3)
    xs_smooth = np.linspace(xs_np[0], xs_np[-1], 300)
    ys_smooth = spl(xs_smooth)
    ax.plot(xs_smooth, ys_smooth, color=GREEN, lw=2.2, alpha=0.85, zorder=3)
except Exception:
    ax.plot(xs, ys, color=GREEN, lw=2.2, alpha=0.85, zorder=3)

# Scatter: merged iterations
for i, (label, spd) in enumerate(iters):
    xi, yi = mapx(i), mapy(spd)
    ax.scatter([xi], [yi], color=GREEN, s=28, zorder=5, alpha=0.9)

# Gold star at peak (opt011)
peak_x, peak_y = mapx(len(iters) - 1), mapy(iters[-1][1])
ax.scatter([peak_x], [peak_y], color=GOLD, s=120, marker="*", zorder=6)
ax.text(peak_x - 0.08, peak_y + 0.18, "2.107×\npeak",
        ha="center", va="bottom", fontsize=7.5, color=GOLD,
        fontweight="bold", zorder=6)

# "Started here" callout at opt001
ax.text(mapx(0) + 0.35, mapy(0.089) + 0.22, "11×\nslower",
        ha="left", va="bottom", fontsize=7, color=RED, alpha=0.85, zorder=5)
ax.scatter([mapx(0)], [mapy(0.089)], color=RED, s=28, zorder=5, alpha=0.85)

# Axis hint labels
for spd_val, label in [(0.5, "0.5×"), (1.0, ""), (1.5, "1.5×"), (2.0, "2.0×")]:
    ax.text(6.38, mapy(spd_val), label, ha="right", va="center",
            fontsize=6, color=GREY, alpha=0.6)

# Label only first and last iteration to anchor the scale
ax.text(mapx(0), 0.40, "opt001", ha="center", va="bottom",
        fontsize=6, color=GREY, alpha=0.55)
ax.text(mapx(len(iters)-1), 0.40, "opt011", ha="center", va="bottom",
        fontsize=6, color=GREY, alpha=0.55)

# Subtle grid lines on right panel only
for sv in [0.5, 1.0, 1.5, 2.0]:
    ax.plot([6.5, 11.8], [mapy(sv), mapy(sv)],
            color="#1a2a3a", lw=0.5, alpha=0.5, zorder=1)

# Ceiling annotation: "hardware ceiling at 500³"
ceiling_y = mapy(2.107) + 0.12
ax.plot([9.5, 11.5], [ceiling_y, ceiling_y],
        color=BLUE_LT, lw=1.0, ls=":", alpha=0.55, zorder=3)
ax.text(11.45, ceiling_y, "arch.\nceiling",
        ha="right", va="center", fontsize=6, color=BLUE_LT,
        alpha=0.65, zorder=4)

# ── Vertical separator ─────────────────────────────────────────────────────────
ax.axvline(6.2, color=BLUE, lw=0.9, alpha=0.3, zorder=4)

# ── Left panel: text content ───────────────────────────────────────────────────

# Tag line
ax.text(0.4, 3.90,
        "AGENTIC ENGINEERING  ·  CUDA OPTIMIZATION  ·  LOCAL OPTIMA",
        ha="left", va="center", fontsize=6.5, color=BLUE_LT,
        alpha=0.8, zorder=5, fontfamily="monospace")

# Hero stat
ax.text(0.4, 3.00, "2.107×",
        ha="left", va="center", fontsize=54, color=WHITE,
        fontweight="bold", zorder=5, alpha=0.97)

# Stat descriptor
ax.text(0.4, 2.45, "GPU speedup achieved vs. CPU baseline",
        ha="left", va="center", fontsize=11, color=CREAM,
        alpha=0.90, zorder=5)

# Green accent line
ax.plot([0.4, 5.9], [2.16, 2.16], color=GREEN, lw=1.8, alpha=0.6, zorder=5)

# Arc story
ax.text(0.4, 1.80,
        "11 optimization passes. 11× slower → 2× faster.",
        ha="left", va="center", fontsize=10.5, color=CREAM,
        alpha=0.88, zorder=5)
ax.text(0.4, 1.45,
        "Then the architecture set the ceiling.",
        ha="left", va="center", fontsize=10.5, color=CREAM,
        alpha=0.88, zorder=5)

# Second accent line
ax.plot([0.4, 5.9], [1.18, 1.18], color=BLUE, lw=0.8, alpha=0.4, zorder=5)

# Supporting detail
ax.text(0.4, 1.00,
        "At 500³ grid: GPU kernels = 2% of total runtime.",
        ha="left", va="center", fontsize=8.5, color=BLUE_LT,
        alpha=0.80, zorder=5)
ax.text(0.4, 0.72,
        "Extension interface expects CPU-resident fields —\nnot designed for GPU.",
        ha="left", va="center", fontsize=8.5, color=BLUE_LT,
        alpha=0.75, zorder=5, multialignment="left")
ax.text(0.4, 0.36,
        "Agentic optimization found the local optimum.\nArchitecture is still a human decision.",
        ha="left", va="center", fontsize=8.5, color=GREEN,
        alpha=0.90, fontweight="bold", zorder=5, multialignment="left")

plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
out = "eng_header_v2.png"
plt.savefig(out, dpi=DPI, bbox_inches="tight", facecolor=DARK_BG, pad_inches=0)
print(f"Saved {out}  ({W_IN*DPI:.0f}×{H_IN*DPI:.0f}px)")
