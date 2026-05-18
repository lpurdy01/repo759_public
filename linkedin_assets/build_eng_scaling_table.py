"""
eng_scaling_table.png — styled table card for the Wall 1 scaling data.
Matches the eng_header_v2 dark color scheme.
Run from linkedin_assets/:  python3 build_eng_scaling_table.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

DPI   = 150
W_IN  = 9.0
H_IN  = 4.2

DARK_BG   = "#0d1b2a"
SURFACE   = "#111f30"
SURFACE2  = "#162840"
BORDER    = "#1e3a55"
BLUE      = "#2d6a9f"
BLUE_LT   = "#4a9eda"
GREEN     = "#2ecc71"
GREEN_DIM = "#1a7a44"
YELLOW    = "#f0c040"
RED       = "#e05040"
RED_DIM   = "#6a2010"
WHITE     = "#ffffff"
CREAM     = "#e8f0f8"
GREY      = "#8a9aaa"
GREY_DIM  = "#3a4a5a"

fig, ax = plt.subplots(figsize=(W_IN, H_IN))
fig.patch.set_facecolor(DARK_BG)
ax.set_facecolor(DARK_BG)
ax.set_xlim(0, 9)
ax.set_ylim(0, 4.2)
ax.axis("off")

# ── Title ──────────────────────────────────────────────────────────────────────
ax.text(4.5, 3.88, "Scaling behavior: CPU vs CUDA at three grid sizes",
        ha="center", va="center", fontsize=11, color=CREAM,
        fontweight="bold", zorder=5)
ax.text(4.5, 3.60, "Wall 1: at 500³, GPU kernels are 2% of total CUDA runtime — Amdahl's ceiling",
        ha="center", va="center", fontsize=8.5, color=BLUE_LT,
        alpha=0.85, zorder=5)

# ── Column headers ─────────────────────────────────────────────────────────────
col_xs   = [0.55, 2.10, 3.55, 5.00, 6.55, 8.20]
col_labels = ["Grid", "CPU\nms/step", "CUDA\nms/step", "CUDA\nkernels", "Kernel\nfraction", ""]
header_y = 3.22

# Header background
hdr = FancyBboxPatch((0.25, 2.98), 8.50, 0.48,
                     boxstyle="round,pad=0.04", linewidth=0,
                     facecolor=SURFACE2, zorder=3)
ax.add_patch(hdr)

for cx, lbl in zip(col_xs[:-1], col_labels[:-1]):
    ax.text(cx, header_y, lbl, ha="center", va="center",
            fontsize=8, color=BLUE_LT, fontweight="bold",
            fontfamily="monospace", zorder=5, multialignment="center")

# ── Data rows ──────────────────────────────────────────────────────────────────
rows = [
    # (grid_label, cpu, cuda_full, kern_ms, kern_frac_pct, kern_color, row_note)
    ("100³",  "2.959",     "1.732",      "0.457 ms", "26%",  GREEN,  "kernels = 26% of CUDA time"),
    ("200³",  "28.513",    "18.967",     "3.456 ms", "18%",  YELLOW, "kernels = 18% of CUDA time"),
    ("500³",  "447.500",   "3,284.167",  "67.309 ms","2%",   RED,    "kernels = 2% of CUDA time"),
]

row_ys   = [2.48, 1.72, 0.96]
bar_maxw = 1.30   # max width of the fraction bar

for row_data, ry in zip(rows, row_ys):
    grid, cpu, cuda, kern, frac, fcolor, note = row_data

    # Row background (alternating)
    bg_color = SURFACE if row_ys.index(ry) % 2 == 0 else DARK_BG
    row_bg = FancyBboxPatch((0.25, ry - 0.30), 8.50, 0.60,
                            boxstyle="round,pad=0.03", linewidth=0,
                            facecolor=bg_color, zorder=2)
    ax.add_patch(row_bg)

    # Grid label (bold)
    ax.text(col_xs[0], ry, grid, ha="center", va="center",
            fontsize=11, color=WHITE, fontweight="bold",
            fontfamily="monospace", zorder=5)

    # CPU ms/step
    ax.text(col_xs[1], ry, cpu, ha="center", va="center",
            fontsize=10, color=CREAM, fontfamily="monospace", zorder=5)

    # CUDA ms/step — color-code by whether it beats CPU
    cuda_val = float(cuda.replace(",", ""))
    cpu_val  = float(cpu.replace(",", ""))
    cuda_color = GREEN if cuda_val < cpu_val else RED
    ax.text(col_xs[2], ry, cuda, ha="center", va="center",
            fontsize=10, color=cuda_color, fontfamily="monospace",
            fontweight="bold", zorder=5)

    # Kernel time
    ax.text(col_xs[3], ry, kern, ha="center", va="center",
            fontsize=10, color=GREY, fontfamily="monospace", zorder=5)

    # Kernel fraction — text + inline bar
    frac_val = int(frac.replace("%", "")) / 100.0
    bar_x    = col_xs[4] - 0.55
    bar_y    = ry - 0.11
    bar_h    = 0.20

    # Bar background track
    track = FancyBboxPatch((bar_x, bar_y), bar_maxw, bar_h,
                           boxstyle="round,pad=0.02", linewidth=0,
                           facecolor=GREY_DIM, alpha=0.5, zorder=3)
    ax.add_patch(track)

    # Filled bar
    fill_w = max(bar_maxw * frac_val, 0.04)
    fill = FancyBboxPatch((bar_x, bar_y), fill_w, bar_h,
                          boxstyle="round,pad=0.02", linewidth=0,
                          facecolor=fcolor, alpha=0.85, zorder=4)
    ax.add_patch(fill)

    # Fraction label
    ax.text(bar_x + bar_maxw + 0.12, ry, frac,
            ha="left", va="center", fontsize=11, color=fcolor,
            fontweight="bold", fontfamily="monospace", zorder=5)

# ── Column separator lines ─────────────────────────────────────────────────────
sep_xs = [1.32, 2.82, 4.27, 5.78]
for sx in sep_xs:
    ax.plot([sx, sx], [0.62, 3.46], color=BORDER, lw=0.7, alpha=0.6, zorder=3)

# ── Callout box for 500³ row ───────────────────────────────────────────────────
callout_y = row_ys[2]
callout = FancyBboxPatch((0.22, callout_y - 0.32), 8.56, 0.64,
                         boxstyle="round,pad=0.04",
                         linewidth=1.2, edgecolor=RED, linestyle="--",
                         facecolor="none", zorder=6, alpha=0.7)
ax.add_patch(callout)

# ── Bottom note ────────────────────────────────────────────────────────────────
ax.text(4.5, 0.42,
        "Infinitely fast kernels at 500³ would improve total CUDA runtime by ~2%.",
        ha="center", va="center", fontsize=8, color=RED, alpha=0.85, zorder=5)
ax.text(4.5, 0.20,
        "The bottleneck is the extension interface — not the kernel.",
        ha="center", va="center", fontsize=8, color=GREY, alpha=0.75, zorder=5)

plt.subplots_adjust(left=0, right=1, top=1, bottom=0)
out = "eng_scaling_table.png"
plt.savefig(out, dpi=DPI, bbox_inches="tight", facecolor=DARK_BG, pad_inches=0.10)
print(f"Saved {out}  ({W_IN*DPI:.0f}×{H_IN*DPI:.0f}px)")
