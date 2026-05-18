"""
Build edu_attribution_template.png — a clean rendered attribution record.
Run from linkedin_assets/:  python3 build_edu_attribution_template.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch

BG       = "#fafafa"
HEADER   = "#1a3a5c"
ROW_A    = "#eef4fb"
ROW_B    = "#ffffff"
ACCENT   = "#2d6a9f"
TEAL     = "#2ecc71"
BORDER   = "#c5d8ed"
TEXT_DRK = "#1a2a3a"
TEXT_MID = "#3a5068"
TEXT_LT  = "#6a8aaa"

fig, ax = plt.subplots(figsize=(9.5, 6.2))
fig.patch.set_facecolor(BG)
ax.set_facecolor(BG)
ax.set_xlim(0, 9.5)
ax.set_ylim(0, 6.2)
ax.axis("off")

# ── Card shadow ───────────────────────────────────────────────────────────────
shadow = FancyBboxPatch((0.28, 0.18), 8.95, 5.72,
                         boxstyle="round,pad=0,rounding_size=0.18",
                         facecolor="#cccccc", edgecolor="none",
                         alpha=0.45, zorder=1)
ax.add_patch(shadow)

# ── Card background ───────────────────────────────────────────────────────────
card = FancyBboxPatch((0.22, 0.22), 8.95, 5.72,
                       boxstyle="round,pad=0,rounding_size=0.18",
                       facecolor=ROW_B, edgecolor=BORDER,
                       linewidth=1.8, zorder=2)
ax.add_patch(card)

# ── Left accent bar ───────────────────────────────────────────────────────────
accent = FancyBboxPatch((0.22, 0.22), 0.22, 5.72,
                         boxstyle="round,pad=0,rounding_size=0.0",
                         facecolor=ACCENT, edgecolor="none", zorder=3)
ax.add_patch(accent)

# ── Header bar ────────────────────────────────────────────────────────────────
header_bg = FancyBboxPatch((0.44, 5.34), 8.73, 0.60,
                            boxstyle="round,pad=0,rounding_size=0.0",
                            facecolor=HEADER, edgecolor="none", zorder=3)
ax.add_patch(header_bg)

ax.text(0.70, 5.64, "ATTRIBUTION RECORD",
        ha="left", va="center", fontsize=10.5, color="white",
        fontweight="bold", fontfamily="monospace", zorder=4)
ax.text(9.05, 5.64, "HW03 / Task 2",
        ha="right", va="center", fontsize=9, color="#aaccee",
        fontfamily="monospace", zorder=4)

# ── Row helper ────────────────────────────────────────────────────────────────

def row(ax, y, h, label, value, row_color=ROW_A, value_color=TEXT_DRK,
        label_bold=False):
    bg = FancyBboxPatch((0.44, y), 8.73, h,
                         boxstyle="round,pad=0,rounding_size=0.0",
                         facecolor=row_color, edgecolor=BORDER,
                         linewidth=0.6, zorder=3)
    ax.add_patch(bg)
    fw = "bold" if label_bold else "normal"
    ax.text(0.70, y + h/2, label,
            ha="left", va="center", fontsize=9, color=TEXT_LT,
            fontfamily="monospace", fontweight=fw, zorder=4)
    ax.text(2.80, y + h/2, value,
            ha="left", va="center", fontsize=9, color=value_color,
            fontfamily="monospace", zorder=4)

# ── Rows ──────────────────────────────────────────────────────────────────────

row(ax, 4.74, 0.58,
    "Task",
    "Implement parallel prefix-sum in CUDA",
    ROW_A)

# AI/Human split row — with visual bar
row_y = 4.14
row(ax, row_y, 0.58, "AI / Human", "", ROW_B)
ax.text(0.70, row_y + 0.29, "AI / Human",
        ha="left", va="center", fontsize=9, color=TEXT_LT,
        fontfamily="monospace", zorder=4)
# bar
bar_x, bar_y, bar_w, bar_h = 2.80, row_y + 0.14, 4.5, 0.30
bar_bg = FancyBboxPatch((bar_x, bar_y), bar_w, bar_h,
                          boxstyle="round,pad=0,rounding_size=0.05",
                          facecolor="#dde8f5", edgecolor=BORDER,
                          linewidth=0.8, zorder=4)
ax.add_patch(bar_bg)
ai_fill = FancyBboxPatch((bar_x, bar_y), bar_w * 0.70, bar_h,
                           boxstyle="round,pad=0,rounding_size=0.05",
                           facecolor=ACCENT, edgecolor="none", zorder=5)
ax.add_patch(ai_fill)
ax.text(bar_x + bar_w * 0.35, bar_y + bar_h/2, "AI  70%",
        ha="center", va="center", fontsize=8.5, color="white",
        fontweight="bold", zorder=6)
ax.text(bar_x + bar_w * 0.85, bar_y + bar_h/2, "Human  30%",
        ha="center", va="center", fontsize=8.5, color=TEXT_MID,
        fontweight="bold", zorder=6)

row(ax, 3.32, 0.80,
    "Agent did",
    "Wrote initial kernel; suggested warp shuffle\n"
    "intrinsics; fixed shared-memory bank conflict.",
    ROW_A, TEXT_DRK)

row(ax, 2.52, 0.78,
    "I verified",
    "Read and understood the kernel. Confirmed\n"
    "output matches CPU reference on 3 inputs.",
    ROW_B, TEXT_DRK)

row(ax, 1.72, 0.78,
    "Prompt",
    "\"Implement parallel reduction for prefix sum;\n"
    "explain warp shuffle vs. bank conflict tradeoff.\"",
    ROW_A, TEXT_MID)

row(ax, 1.12, 0.58,
    "Human-authored",
    "Conceptual analysis section; submission writeup.",
    ROW_B, TEAL)

# ── Separator line ────────────────────────────────────────────────────────────
ax.plot([0.44, 9.17], [1.10, 1.10], color=BORDER, linewidth=1.2, zorder=4)

# ── Footer ────────────────────────────────────────────────────────────────────
footer = FancyBboxPatch((0.44, 0.22), 8.73, 0.88,
                          boxstyle="round,pad=0,rounding_size=0.0",
                          facecolor="#f0f6ff", edgecolor="none", zorder=3)
ax.add_patch(footer)
ax.text(0.70, 0.66,
        "Attribution is not bureaucracy — it makes AI-assisted work discussable.",
        ha="left", va="center", fontsize=8.5, color=TEXT_MID,
        style="italic", zorder=4)
ax.text(0.70, 0.38,
        "Each submission includes one record per task. Format: docs/attribution-template.md",
        ha="left", va="center", fontsize=7.8, color=TEXT_LT,
        fontfamily="monospace", zorder=4)

plt.tight_layout(pad=0)
out = "edu_attribution_template.png"
plt.savefig(out, dpi=150, bbox_inches="tight", facecolor=BG)
print(f"Saved {out}")
