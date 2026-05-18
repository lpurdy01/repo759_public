"""
Redesigned homework-workflow diagrams — no crossing arrows.
Run from linkedin_assets/:  python3 build_edu_workflow_diagrams.py
Outputs: edu_workflow_layers.png, edu_workflow_assignment.png, edu_workflow_context.png
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np

# ── Shared palette ─────────────────────────────────────────────────────────────
BG        = "#f7f9fc"
NAVY      = "#1a3a5c"
BLUE      = "#2d6a9f"
BLUE_LT   = "#4a9eda"
TEAL      = "#1a7a5c"
TEAL_LT   = "#2ecc9f"
PURPLE    = "#4a2080"
PURPLE_LT = "#8060c0"
GREEN     = "#1a5c33"
GREEN_LT  = "#2ecc71"
GREY      = "#5a6a7a"
WHITE     = "#ffffff"


def rounded_rect(ax, cx, cy, w, h, facecolor, edgecolor=WHITE, lw=1.5,
                 alpha=0.92, radius=0.12, zorder=3):
    patch = FancyBboxPatch(
        (cx - w / 2, cy - h / 2), w, h,
        boxstyle=f"round,pad=0,rounding_size={radius}",
        facecolor=facecolor, edgecolor=edgecolor,
        linewidth=lw, alpha=alpha, zorder=zorder,
    )
    ax.add_patch(patch)
    return patch


def node(ax, cx, cy, w, h, label, facecolor, textcolor=WHITE,
         fontsize=9, alpha=0.92, radius=0.12, bold=False,
         edgecolor=WHITE, lw=1.5):
    rounded_rect(ax, cx, cy, w, h, facecolor, edgecolor=edgecolor,
                 lw=lw, alpha=alpha, radius=radius)
    ax.text(cx, cy, label, ha="center", va="center",
            fontsize=fontsize, color=textcolor,
            fontweight="bold" if bold else "normal",
            zorder=4, multialignment="center")


def group_box(ax, x, y, w, h, label, color, alpha=0.11, label_above=True):
    FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0,rounding_size=0.15",
        facecolor=color, edgecolor=color,
        linewidth=2, alpha=alpha, zorder=1,
    )
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0,rounding_size=0.15",
        facecolor=color, edgecolor="none",
        linewidth=0, alpha=alpha, zorder=1,
    ))
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0,rounding_size=0.15",
        facecolor="none", edgecolor=color,
        linewidth=1.8, alpha=0.55, zorder=2,
    ))
    if label:
        if label_above:
            ax.text(x + w / 2, y + h + 0.07, label,
                    ha="center", va="bottom", fontsize=9, color=color,
                    fontweight="bold", alpha=0.9, zorder=5)
        else:
            ax.text(x + w / 2, y - 0.07, label,
                    ha="center", va="top", fontsize=9, color=color,
                    fontweight="bold", alpha=0.9, zorder=5)


def arrow(ax, x1, y1, x2, y2, color=GREY, lw=1.6, rad=0.0, shrink=5,
          dashed=False, zorder=5):
    ax.annotate(
        "", xy=(x2, y2), xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>", color=color, lw=lw,
            linestyle="dashed" if dashed else "solid",
            connectionstyle=f"arc3,rad={rad}",
            mutation_scale=14,
            shrinkA=shrink, shrinkB=shrink,
        ),
        zorder=zorder,
    )


# ══════════════════════════════════════════════════════════════════════════════
# DIAGRAM 1: Knowledge Layers
# Layout: three group boxes stacked vertically on LEFT → LLM node on RIGHT
# All three arrows go left→right from each group to LLM — no crossing possible.
# ══════════════════════════════════════════════════════════════════════════════

def build_layers():
    fig, ax = plt.subplots(figsize=(11, 7.2))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 7.2)
    ax.axis("off")

    ax.set_title("What A Good Agent Needs — Three Layers of Workspace Context",
                 fontsize=12, color=NAVY, fontweight="bold", pad=12)

    # Group layout: left side x=0.25 to x=7.0 (width 6.75), stacked vertically
    # Extra vertical spacing so group labels don't clip into the group above
    grp_x, grp_w = 0.25, 6.75
    grp_h = 1.70
    # Bottom y-coords: gap between consecutive groups is 0.40 (≈3× label height)
    grp_ys  = [4.55, 2.55, 0.45]
    colors  = [BLUE, TEAL, PURPLE]
    labels  = ["Static Truth Sources", "Distilled Memory", "Skills & Process"]
    contents = [
        [("Assignment Specs", "course materials"),
         ("Lecture Extracts", "key concepts"),
         ("Course Repo",      "reference code")],
        [("AGENTS.md",    "operating rules"),
         ("CLAUDE.md",    "distilled context"),
         ("docs/ notes",  "accumulated memory")],
        [("Slurm Scripts",  "job workflows"),
         ("Templates",      "PDF export"),
         ("Benchmarks",     "correctness checks")],
    ]

    n_nodes  = 3
    node_w   = (grp_w - 0.7) / n_nodes - 0.15
    node_h   = grp_h - 0.45
    node_gap = (grp_w - 0.6 - n_nodes * node_w) / (n_nodes - 1)

    group_arrow_src = []
    for gi, (gy, color, glabel, items) in enumerate(
            zip(grp_ys, colors, labels, contents)):
        group_box(ax, grp_x, gy, grp_w, grp_h, glabel, color)

        ny = gy + grp_h / 2
        for j, (top_line, bot_line) in enumerate(items):
            nx = grp_x + 0.3 + node_w / 2 + j * (node_w + node_gap)
            node(ax, nx, ny, node_w, node_h,
                 f"{top_line}\n{bot_line}", color, fontsize=9.5)

        group_arrow_src.append((grp_x + grp_w, ny))

    # LLM node on the right, centered vertically across all three groups
    llm_cx = 9.6
    llm_cy = grp_ys[1] + grp_h / 2   # middle group center
    llm_w, llm_h = 2.0, 4.4          # tall enough to visually span all three groups
    rounded_rect(ax, llm_cx, llm_cy, llm_w, llm_h, NAVY,
                 edgecolor=WHITE, lw=2.5, radius=0.25, zorder=3)
    ax.text(llm_cx, llm_cy, "LLM\nContext\nWindow",
            ha="center", va="center", fontsize=11, color=WHITE,
            fontweight="bold", zorder=4)

    # Arrows from right edge of each group to LLM left edge — fan shape, no crossing
    for (ax_src, ay_src), color in zip(group_arrow_src, colors):
        arrow(ax, ax_src, ay_src, llm_cx - llm_w / 2, llm_cy,
              color=color, lw=2.4, shrink=4)

    ax.text(5.0, 0.10,
            "The repo is the durable part of the agent — not the model, not the chat session.",
            ha="center", va="bottom", fontsize=9, color=GREY, style="italic")

    plt.tight_layout(pad=0.4)
    plt.savefig("edu_workflow_layers.png", dpi=150, bbox_inches="tight",
                facecolor=BG)
    print("Saved edu_workflow_layers.png")
    plt.close()


# ══════════════════════════════════════════════════════════════════════════════
# DIAGRAM 2: Assignment Loop  — single column, 10 steps top to bottom
# Loop-back arrow on the right margin. "Human-authored" = badge on step 9.
# No winding, no crossing.
# ══════════════════════════════════════════════════════════════════════════════

def build_assignment_loop():
    steps = [
        ("1. Convert specs & lecture\nto agent-readable formats",  BLUE),
        ("2. Initialize HWXX/\nattribution & transcripts",         BLUE),
        ("3. Develop locally\nwith agent in repo context",         PURPLE),
        ("4. Upload source files\nto Euler via gateway",           PURPLE),
        ("5. Run via sbatch\non GPU compute nodes",                PURPLE),
        ("6. Download outputs\nand generate plots",                PURPLE),
        ("7. Record attribution\nand prompt summaries",            TEAL),
        ("8. Cache session\ntranscript",                           TEAL),
        ("9. Write conceptual\nanalysis manually",                 GREEN),
        ("10. Export Markdown\nsubmission to PDF",                 NAVY),
    ]
    phase_labels = [
        ("Setup", BLUE),
        ("Setup", BLUE),
        ("Execute", PURPLE),
        ("Execute", PURPLE),
        ("Execute", PURPLE),
        ("Execute", PURPLE),
        ("Record", TEAL),
        ("Record", TEAL),
        ("Human", GREEN),
        ("Export", NAVY),
    ]

    n      = len(steps)
    fig_w  = 5.8
    top_y  = 9.3    # y of top step center
    box_h  = 0.72
    gap    = 0.22
    step_h = box_h + gap

    fig_h  = top_y + box_h / 2 + 0.7
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, fig_w)
    ax.set_ylim(0, fig_h)
    ax.axis("off")

    ax.set_title("The Homework Pipeline — Assignment Loop",
                 fontsize=12, color=NAVY, fontweight="bold", pad=12)

    box_cx = 2.9          # center x for step boxes
    box_w  = 4.4          # box width
    phase_strip_x = 0.18  # center x of phase strip
    loop_x = 5.55         # x-coord for the right-side loop-back lane

    step_ys = [top_y - i * step_h for i in range(n)]

    # Draw phase background strips (subtle colored band behind boxes)
    phase_groups = {}
    for i, (_, color) in enumerate(phase_labels):
        key = (color, phase_labels[i][0])
        phase_groups.setdefault(key, []).append(i)

    # Draw vertical phase strip on far left + phase section labels
    # Label on the first step of each new phase, rotated to fit the narrow margin
    prev_phase = None
    for i in range(n):
        phase_name, color = phase_labels[i]
        y_center = step_ys[i]
        ax.plot([0.06, 0.06], [y_center - box_h / 2, y_center + box_h / 2],
                color=color, lw=7, solid_capstyle="round", zorder=2, alpha=0.55)
        if color != prev_phase:
            # Short label rotated 90° along the strip — fits cleanly in the margin
            short = {"Setup": "SETUP", "Execute": "EXEC",
                     "Record": "LOG", "Human": "HUMAN", "Export": "PDF"}[phase_name]
            ax.text(0.06, y_center, short, ha="center", va="center",
                    fontsize=5.5, color=WHITE, fontweight="bold",
                    rotation=90, alpha=0.95, zorder=4)
        prev_phase = color

    # Draw step boxes and down-arrows
    for i, (y, (label, color)) in enumerate(zip(step_ys, steps)):
        is_human = (i == 8)
        edge = GREEN_LT if is_human else WHITE
        elw  = 2.5 if is_human else 1.5
        node(ax, box_cx, y, box_w, box_h, label, color,
             fontsize=8.5, bold=is_human, edgecolor=edge, lw=elw)

        # "Human-authored" badge on step 9
        if is_human:
            badge_x = box_cx + box_w / 2 + 0.12
            ax.text(badge_x, y, "★ Human-authored",
                    ha="left", va="center", fontsize=7.5, color=GREEN,
                    fontweight="bold", zorder=5)

        # Down arrow to next step
        if i < n - 1:
            arrow(ax, box_cx, y - box_h / 2, box_cx, step_ys[i + 1] + box_h / 2,
                  color=color, lw=1.6, shrink=3)

    # Loop-back: step 10 (index 9) → step 1 (index 0) via right-margin lane
    y_start = step_ys[n - 1] - box_h / 2   # bottom of last box
    y_end   = step_ys[0] + box_h / 2        # top of first box
    right_edge = box_cx + box_w / 2

    # Three-segment path: right → down lane → up → arrow into first box
    ax.plot([right_edge, loop_x], [step_ys[n - 1], step_ys[n - 1]],
            color=BLUE_LT, lw=1.4, ls="--", zorder=3)
    ax.plot([loop_x, loop_x], [y_start, y_end],
            color=BLUE_LT, lw=1.4, ls="--", zorder=3)
    arrow(ax, loop_x, step_ys[0], right_edge, step_ys[0],
          color=BLUE_LT, lw=1.4, shrink=3, dashed=True)

    ax.text(loop_x + 0.08, (y_start + y_end) / 2,
            "next\nassignment",
            ha="left", va="center", fontsize=7, color=BLUE_LT,
            style="italic")

    plt.tight_layout(pad=0.4)
    plt.savefig("edu_workflow_assignment.png", dpi=150, bbox_inches="tight",
                facecolor=BG)
    print("Saved edu_workflow_assignment.png")
    plt.close()


# ══════════════════════════════════════════════════════════════════════════════
# DIAGRAM 3: Agent Context Model
# Layout:
#   Row 1 (top):   Wide context group [Truth | Memory | Workspace]
#   Row 2 (mid):   LLM Session (centered)
#   Row 3:         Actions (left)     Artifacts (right)
#   Row 4 (bot):   Human Review (centered)
#   Feedback:      Dashed arc from Human Review back to LLM, routed LEFT
#
# Arrow directions:
#   Context→LLM: straight down   (one arrow from group to LLM)
#   LLM→Actions: diagonal left+down
#   LLM→Artifacts: diagonal right+down
#   Actions→HumanReview: diagonal right+down  (no cross with LLM→Artifacts)
#   Artifacts→HumanReview: diagonal left+down (no cross with LLM→Actions)
#   HumanReview→LLM: dashed arc left side
# ══════════════════════════════════════════════════════════════════════════════

def build_context_model():
    fig, ax = plt.subplots(figsize=(11, 7.5))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 7.5)
    ax.axis("off")

    ax.set_title("Agent Design Model — Context, Actions, and Human Review",
                 fontsize=12, color=NAVY, fontweight="bold", pad=12)

    # ── Row 1: Context group (top) ────────────────────────────────────────────
    ctx_y_bot = 6.0
    ctx_h     = 1.1
    ctx_x     = 0.4
    ctx_w     = 10.2
    group_box(ax, ctx_x, ctx_y_bot, ctx_w, ctx_h, "Context Fed to LLM", BLUE)

    ctx_items = [
        ("Permanent\nGround Truth",    "assignment specs · lecture notes",     BLUE),
        ("Distilled\nMemory",          "AGENTS.md · CLAUDE.md · docs/",        TEAL),
        ("Repository\nWorkspace",      "HWXX/ · evolving notes",               BLUE_LT),
    ]
    n_ctx = len(ctx_items)
    ctx_node_w = (ctx_w - 0.6) / n_ctx - 0.15
    ctx_cy = ctx_y_bot + ctx_h / 2
    for j, (top, bot, color) in enumerate(ctx_items):
        cx = ctx_x + 0.3 + ctx_node_w / 2 + j * (ctx_node_w + 0.15)
        node(ax, cx, ctx_cy, ctx_node_w, ctx_h - 0.25,
             f"{top}\n{bot}", color, fontsize=8.0,
             textcolor=WHITE if color != BLUE_LT else NAVY)

    # ── Row 2: LLM Session (center) ───────────────────────────────────────────
    llm_cx, llm_cy = 5.5, 4.6
    llm_w,  llm_h  = 3.0, 0.9
    node(ax, llm_cx, llm_cy, llm_w, llm_h, "LLM Session  (Claude Code)",
         NAVY, fontsize=10, bold=True, radius=0.18)

    # Context → LLM (single straight-down arrow from group bottom center)
    arrow(ax, llm_cx, ctx_y_bot, llm_cx, llm_cy + llm_h / 2,
          color=BLUE, lw=2.2, shrink=4)

    # ── Row 3: Actions (left) + Artifacts (right) ─────────────────────────────
    # Actions group shifted right to leave a clear left-margin lane for feedback
    act_grp_x = 1.1
    act_cx,  act_cy  = act_grp_x + 1.85, 3.05
    art_grp_x = 6.1
    art_cx,  art_cy  = art_grp_x + 2.25, 3.05

    group_box(ax, act_grp_x, 2.35, 3.7, 1.3, "Actions", PURPLE)
    node(ax, act_grp_x + 0.95, act_cy, 1.55, 0.72, "Scripts\n& Tools",    PURPLE, fontsize=8.5)
    node(ax, act_grp_x + 2.75, act_cy, 1.65, 0.72, "Slurm Jobs\n(Euler GPU)", PURPLE, fontsize=8.5)

    group_box(ax, art_grp_x, 2.35, 4.5, 1.3, "Artifacts & Records", TEAL)
    node(ax, art_grp_x + 0.85, art_cy, 1.45, 0.72, "Results\n& Plots",    TEAL, fontsize=8.0)
    node(ax, art_grp_x + 2.3,  art_cy, 1.45, 0.72, "Transcripts",          TEAL, fontsize=8.0)
    node(ax, art_grp_x + 3.7,  art_cy, 1.35, 0.72, "Attribution\nFiles",   TEAL, fontsize=8.0)

    # LLM → Actions (diagonal left+down, targets top-center of Actions group)
    arrow(ax, llm_cx - llm_w / 2, llm_cy,
          act_grp_x + 1.85, act_cy + 0.65,
          color=PURPLE_LT, lw=1.8, shrink=5)
    # LLM → Artifacts (diagonal right+down, targets top-center of Artifacts group)
    arrow(ax, llm_cx + llm_w / 2, llm_cy,
          art_grp_x + 2.25, art_cy + 0.65,
          color=TEAL_LT, lw=1.8, shrink=5)

    # ── Row 4: Human Review (bottom center) ───────────────────────────────────
    hr_cx, hr_cy = 5.5, 1.2
    hr_w,  hr_h  = 5.0, 0.80
    node(ax, hr_cx, hr_cy, hr_w, hr_h,
         "Human Review & Conceptual Analysis", GREEN, fontsize=9, bold=True)

    # Actions → Human Review
    arrow(ax, act_cx, act_cy - 0.36, hr_cx - hr_w / 2 + 0.4, hr_cy + hr_h / 2,
          color=GREEN_LT, lw=1.6, shrink=5)
    # Artifacts → Human Review
    arrow(ax, art_cx, art_cy - 0.36, hr_cx + hr_w / 2 - 0.4, hr_cy + hr_h / 2,
          color=GREEN_LT, lw=1.6, shrink=5)

    # ── Feedback: Human Review → LLM (clean backwards-C, left margin lane)
    # Three straight segments:
    #   1. HR left edge → left to lane at x=0.25  (horizontal)
    #   2. x=0.25 → up to LLM center y            (vertical)
    #   3. x=0.25 → right to LLM left edge        (horizontal, with arrowhead)
    # Lane at x=0.25 clears the Actions group (starts at x=1.1)
    fb_x     = 0.25
    fb_y_top = llm_cy   # arrive at same height as LLM center

    ax.plot([hr_cx - hr_w / 2, fb_x], [hr_cy, hr_cy],
            color=GREEN, lw=1.4, ls="--", zorder=4)
    ax.plot([fb_x, fb_x], [hr_cy, fb_y_top],
            color=GREEN, lw=1.4, ls="--", zorder=4)
    # Final horizontal arrow into LLM left side
    ax.annotate(
        "", xy=(llm_cx - llm_w / 2, llm_cy), xytext=(fb_x, fb_y_top),
        arrowprops=dict(arrowstyle="-|>", color=GREEN, lw=1.4,
                        linestyle="dashed", connectionstyle="arc3,rad=0",
                        mutation_scale=14, shrinkA=0, shrinkB=5),
        zorder=5,
    )

    # Label above the Actions group top so it doesn't overlap
    ax.text(fb_x + 0.12, act_cy + 0.75,
            "feeds back\nto context",
            ha="left", va="center", fontsize=7.5, color=GREEN,
            style="italic", zorder=5)

    plt.tight_layout(pad=0.4)
    plt.savefig("edu_workflow_context.png", dpi=150, bbox_inches="tight",
                facecolor=BG)
    print("Saved edu_workflow_context.png")
    plt.close()


if __name__ == "__main__":
    build_layers()
    build_assignment_loop()
    build_context_model()
    print("All diagrams complete.")
