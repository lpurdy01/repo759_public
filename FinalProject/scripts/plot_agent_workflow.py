#!/usr/bin/env python3
"""Generate the manager/subagent workflow diagram for the final report."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


REPO = Path(__file__).resolve().parents[2]
OUT_DIR = REPO / "results" / "plots"


def box(ax, x, y, w, h, text, fc, ec, fs=9, bold=False):
    p = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.035,rounding_size=0.035",
        facecolor=fc, edgecolor=ec, linewidth=1.45,
    )
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, fontweight="bold" if bold else "normal",
            color="#111827")


def arrow(ax, start, end, label=None, rad=0.0):
    ax.add_patch(FancyArrowPatch(
        start, end, arrowstyle="-|>", mutation_scale=12,
        linewidth=1.55, color="#64748b",
        connectionstyle=f"arc3,rad={rad}",
        shrinkA=5, shrinkB=5,
    ))
    if label:
        ax.text((start[0] + end[0]) / 2, (start[1] + end[1]) / 2,
                label, ha="center", va="center", fontsize=7.8,
                color="#64748b", bbox=dict(boxstyle="round,pad=0.12",
                                           fc="white", ec="none", alpha=0.9))


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(15, 7.4))
    ax.set_xlim(0, 13.5)
    ax.set_ylim(0, 7.4)
    ax.axis("off")
    ax.set_title("Manager/Subagent Architecture for Agentic CUDA Optimization",
                 fontsize=15, fontweight="bold", pad=18)

    # Main loop boxes.
    top_y = 5.35
    box(ax, 0.4, top_y, 1.55, 0.85, "Levi / human\nreview gate",
        "#fff7ed", "#ea580c", 8.7, True)
    box(ax, 2.35, top_y, 1.55, 0.85, "Manager agent\nstate + tasking",
        "#eff6ff", "#2563eb", 8.7, True)
    box(ax, 4.30, top_y, 1.55, 0.85, "Worker subagent\nbounded attempt",
        "#f5f3ff", "#7c3aed", 8.7, True)
    box(ax, 6.25, top_y, 1.55, 0.85, "Proposal file\noptNNN_M.md",
        "#f8fafc", "#64748b", 8.5)
    box(ax, 8.20, top_y, 1.55, 0.85, "Review\napprove/revise",
        "#fff7ed", "#ea580c", 8.7, True)
    box(ax, 10.15, top_y, 1.55, 0.85, "Freerun\ncode + gates",
        "#f5f3ff", "#7c3aed", 8.7, True)

    right_x = 10.15
    box(ax, right_x, 3.75, 1.55, 0.85, "Gateway API\nsubmit + poll",
        "#ecfeff", "#0891b2", 8.7, True)
    box(ax, right_x, 2.15, 1.55, 0.85, "Euler Slurm\ncompile/test/bench",
        "#f0fdf4", "#16a34a", 8.3, True)
    box(ax, 8.20, 0.75, 1.55, 0.85, "Results captured\nlogs, HDF5,\nms/step",
        "#f8fafc", "#64748b", 8.1)
    box(ax, 6.25, 0.75, 1.55, 0.85, "Decision\nmerge or reject",
        "#fff7ed", "#ea580c", 8.7, True)
    box(ax, 4.30, 0.75, 1.55, 0.85, "Record result\niterations.json\nproposal note",
        "#f8fafc", "#64748b", 8.0)
    box(ax, 2.35, 0.75, 1.55, 0.85, "Feedback loop\nnew constraints\nnext attempt",
        "#fef3c7", "#d97706", 8.2, True)

    # Side support boxes.
    box(ax, 0.4, 2.9, 1.8, 1.05,
        "Project memory\nAGENT_PROMPT.md\nproposals/INDEX.md",
        "#f8fafc", "#64748b", 8.0)
    box(ax, 5.15, 2.35, 1.9, 0.95,
        "Safety + cost controls\nSlurm only\nsubscription slots",
        "#fefce8", "#ca8a04", 8.0, True)

    # Main loop arrows.
    arrow(ax, (1.95, 5.78), (2.35, 5.78), "goals")
    arrow(ax, (3.90, 5.78), (4.30, 5.78), "spawn")
    arrow(ax, (5.85, 5.78), (6.25, 5.78), "draft")
    arrow(ax, (7.80, 5.78), (8.20, 5.78), "submit")
    arrow(ax, (9.75, 5.78), (10.15, 5.78), "approve")
    arrow(ax, (10.92, 5.35), (10.92, 4.60), "freerun")
    arrow(ax, (10.92, 3.75), (10.92, 3.00), "sbatch")
    arrow(ax, (10.15, 2.45), (9.75, 1.18), "logs")
    arrow(ax, (8.20, 1.18), (7.80, 1.18), "evaluate")
    arrow(ax, (6.25, 1.18), (5.85, 1.18), "record")
    arrow(ax, (4.30, 1.18), (3.90, 1.18), "learn")
    arrow(ax, (2.35, 1.18), (3.12, 5.35), "update manager", rad=-0.16)

    # Support arrows, deliberately dashed-light style using simple arrows.
    arrow(ax, (1.30, 3.95), (2.65, 5.35), "context", rad=-0.08)
    arrow(ax, (7.05, 2.82), (10.15, 4.18), "rules", rad=-0.10)

    ax.text(13.15, 0.22,
            "Artifacts: proposals/, swarm/, gateway/, scripts/, results/",
            ha="right", va="bottom", fontsize=8.4, color="#64748b")

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(OUT_DIR / f"fig10_agent_workflow.{ext}",
                    bbox_inches="tight", dpi=190)
    plt.close(fig)
    print(f"Wrote {OUT_DIR / 'fig10_agent_workflow.png'}")


if __name__ == "__main__":
    main()
