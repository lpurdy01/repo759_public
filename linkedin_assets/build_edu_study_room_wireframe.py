"""
Build edu_study_room_wireframe.png — structural layout for the study room
two-panel illustration. Shows intended proportions and element placement.
This is the brief for Nano Banana Pro, not the final asset.
Run from linkedin_assets/:  python3 build_edu_study_room_wireframe.py
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import matplotlib.patheffects as pe

W, H = 14, 7.3
fig, ax = plt.subplots(figsize=(W, H))
fig.patch.set_facecolor("#1a1a2e")
ax.set_facecolor("#1a1a2e")
ax.set_xlim(0, 14)
ax.set_ylim(0, 7.3)
ax.axis("off")

# ── Helper ────────────────────────────────────────────────────────────────────

def box(ax, x, y, w, h, color, label, sublabel=None, fontsize=9, alpha=0.85,
        radius=0.18, label_color="white", bold=False):
    patch = FancyBboxPatch((x, y), w, h,
                           boxstyle=f"round,pad=0,rounding_size={radius}",
                           facecolor=color, edgecolor="white",
                           linewidth=1.2, alpha=alpha, zorder=3)
    ax.add_patch(patch)
    fw = "bold" if bold else "normal"
    ax.text(x + w/2, y + h/2 + (0.12 if sublabel else 0),
            label, ha="center", va="center",
            fontsize=fontsize, color=label_color, fontweight=fw, zorder=4)
    if sublabel:
        ax.text(x + w/2, y + h/2 - 0.22,
                sublabel, ha="center", va="center",
                fontsize=fontsize - 1.5, color=label_color, alpha=0.82, zorder=4,
                style="italic")

def divider_line(ax):
    ax.axvline(7.0, color="white", linewidth=2.5, alpha=0.5,
               linestyle="--", zorder=2)
    ax.text(7.0, 3.65, "Same model.\nDifferent\nenvironment.",
            ha="center", va="center", fontsize=9, color="white",
            alpha=0.9, fontweight="bold",
            bbox=dict(facecolor="#1a1a2e", edgecolor="white",
                      boxstyle="round,pad=0.3", linewidth=1.2, alpha=0.95),
            zorder=5)

# ══ PANEL A — Left: The Scaffolded Agent ════════════════════════════════════

# Room background
room_a = FancyBboxPatch((0.25, 0.45), 6.5, 6.55,
                         boxstyle="round,pad=0,rounding_size=0.3",
                         facecolor="#0d2137", edgecolor="#4a9eda",
                         linewidth=2, alpha=0.9, zorder=1)
ax.add_patch(room_a)

ax.text(3.5, 6.7, 'PANEL A  —  "The Scaffolded Agent"',
        ha="center", va="center", fontsize=11, color="#4a9eda",
        fontweight="bold", zorder=5)

# Agent figure (center desk)
agent = plt.Circle((3.5, 3.0), 0.38, color="#2ecc71", zorder=5, alpha=0.95)
ax.add_patch(agent)
ax.text(3.5, 3.0, "AI", ha="center", va="center",
        fontsize=11, color="#0d2137", fontweight="bold", zorder=6)
ax.text(3.5, 2.45, "Agent", ha="center", va="center",
        fontsize=8.5, color="#2ecc71", fontweight="bold", zorder=6)

# Desk below agent
desk = FancyBboxPatch((2.6, 2.65), 1.8, 0.28,
                       boxstyle="round,pad=0,rounding_size=0.06",
                       facecolor="#4a3520", edgecolor="#a07840",
                       linewidth=1.5, alpha=0.95, zorder=4)
ax.add_patch(desk)

# ── Artifact boxes around the agent ──────────────────────────────────────────

# Top-left: Truth Sources (bookshelf)
box(ax, 0.55, 5.3, 2.4, 0.92, "#1e5f8a",
    "[BOOKS]  Truth Sources",
    "assignment specs · lecture notes\ncourse repo", fontsize=8, bold=True)

# Top-right: Memory (notebook)
box(ax, 3.85, 5.3, 2.7, 0.92, "#1a5c33",
    "[NOTEBOOK]  Memory",
    "CLAUDE.md · AGENTS.md\naccumulated docs", fontsize=8, bold=True)

# Left: Tools (terminal)
box(ax, 0.55, 3.6, 2.0, 0.92, "#4a2060",
    "[>_]  Tools",
    "Slurm scripts\nanalysis · export", fontsize=8, bold=True)

# Right: Feedback (test sheet)
box(ax, 4.7, 3.6, 1.85, 0.92, "#7a4010",
    "[CHART]  Feedback",
    "correctness checks\nbenchmark outputs", fontsize=8, bold=True)

# Bottom-left: Attribution (binder)
box(ax, 0.55, 0.65, 2.4, 0.92, "#5a1a1a",
    "[LOG]  Attribution",
    "transcripts\npct records", fontsize=8, bold=True)

# Bottom-right: Verification gate
box(ax, 3.85, 0.65, 2.7, 0.92, "#1a4a4a",
    "[OK]  Verification Gate",
    "output checked\nbefore approval", fontsize=8, bold=True)

# Arrows from artifacts to agent (thin, dashed)
arrow_kw = dict(arrowstyle="->", color="#aaaaaa", lw=0.9, linestyle="dashed")
for start, end in [
    ((1.75, 5.3),  (3.2, 3.4)),   # truth → agent
    ((3.85, 5.76), (3.65, 3.4)),  # memory → agent
    ((2.55, 4.06), (3.12, 3.2)),  # tools → agent
    ((4.70, 4.06), (3.88, 3.2)),  # feedback → agent
    ((1.75, 1.57), (3.12, 2.65)), # attribution → agent
    ((3.85, 1.57), (3.88, 2.65)), # verification → agent
]:
    ax.annotate("", xy=end, xytext=start,
                arrowprops=arrow_kw, zorder=3)

ax.text(3.5, 0.25, "The agent in a workspace",
        ha="center", va="center", fontsize=9.5, color="#4a9eda",
        fontstyle="italic", zorder=5)

# ══ PANEL B — Right: The Chat Window ════════════════════════════════════════

# Room background — stark, empty
room_b = FancyBboxPatch((7.25, 0.45), 6.5, 6.55,
                         boxstyle="round,pad=0,rounding_size=0.3",
                         facecolor="#111111", edgecolor="#555555",
                         linewidth=2, alpha=0.9, zorder=1)
ax.add_patch(room_b)

ax.text(10.5, 6.7, 'PANEL B  —  "The Chat Window"',
        ha="center", va="center", fontsize=11, color="#888888",
        fontweight="bold", zorder=5)

# Human figure
human = plt.Circle((10.5, 4.65), 0.32, color="#555555", zorder=5, alpha=0.9)
ax.add_patch(human)
ax.text(10.5, 4.65, "H", ha="center", va="center",
        fontsize=11, color="white", fontweight="bold", zorder=6)
ax.text(10.5, 3.9, "Student", ha="center", va="center",
        fontsize=8.5, color="#888888", fontweight="bold", zorder=6)

# Arrow: student pasting into chat
ax.annotate("", xy=(10.5, 2.8), xytext=(10.5, 3.7),
            arrowprops=dict(arrowstyle="->", color="#666666", lw=1.5), zorder=4)

# Chat window box
chat = FancyBboxPatch((8.4, 1.6), 4.2, 1.1,
                       boxstyle="round,pad=0,rounding_size=0.18",
                       facecolor="#1e1e1e", edgecolor="#555555",
                       linewidth=1.5, alpha=0.95, zorder=4)
ax.add_patch(chat)
ax.text(10.5, 2.25, "Paste prompt here...",
        ha="center", va="center", fontsize=9, color="#666666",
        style="italic", zorder=5)
ax.text(10.5, 2.00, "ChatGPT / Copilot",
        ha="center", va="center", fontsize=8, color="#444444", zorder=5)

# Empty space indicators
for y in [5.1, 5.5, 5.9]:
    ax.plot([8.5, 12.5], [y, y], color="#222222", linewidth=1.0,
            linestyle=":", zorder=2, alpha=0.5)
ax.text(10.5, 5.5, "(empty — no context, no memory,\nno tools, no verification)",
        ha="center", va="center", fontsize=8.5, color="#444444",
        style="italic", zorder=5)

ax.text(10.5, 0.25, "Copy → paste → hope",
        ha="center", va="center", fontsize=9.5, color="#666666",
        fontstyle="italic", zorder=5)

# ══ Divider ══════════════════════════════════════════════════════════════════

divider_line(ax)

# ══ Bottom caption ════════════════════════════════════════════════════════════

ax.text(7.0, -0.0,
        "\"The difference between an agent that can one-shot a homework pipeline"
        " and a student using a chat window is not the model. It's everything around it.\"",
        ha="center", va="bottom", fontsize=8.5, color="white",
        alpha=0.7, style="italic", zorder=5)

plt.tight_layout(pad=0.3)
out = "edu_study_room_wireframe.png"
plt.savefig(out, dpi=140, bbox_inches="tight", facecolor="#1a1a2e")
print(f"Saved {out}")
