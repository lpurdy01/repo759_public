#!/usr/bin/env python3
"""
Generate a final-project development timeline figure.

This is a manually laid-out milestone timeline. The layout intentionally keeps
the original clean swimlane + callout style, but places every label explicitly so
the dense March optimization period and later plateau/debugging period remain
readable.
"""

from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt


REPO = Path(__file__).resolve().parents[2]
FP_DIR = REPO
OUT_DIR = FP_DIR / "results" / "plots"


def dt(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d")


LANES = {
    "Course / repo foundation": 6.35,
    "CUDA backend": 4.85,
    "Agentic optimization": 3.35,
    "Cost / orchestration": 1.85,
    "Advanced attempts": 0.35,
}


EVENTS = [
    # Course / repo foundation
    ("2026-01-27", "Course / repo foundation", "AI/HPC repo rules\nAGENTS.md, session-start workflow",
     "2026-01-27", 4.42, "#64748b"),
    ("2026-02-22", "Course / repo foundation", "Lecture knowledge base\ncourse context readable to agents",
     "2026-02-12", 5.45, "#64748b"),
    ("2026-02-23", "Course / repo foundation", "Benchmarking toolkit\nNCU parsing, roofline, GPU specs",
     "2026-02-23", 7.02, "#64748b"),
    ("2026-04-14", "Course / repo foundation", "Nsight profiling workflow\nCompute / Systems artifacts",
     "2026-04-18", 4.35, "#64748b"),

    # CUDA backend, dense March cluster
    ("2026-03-06", "CUDA backend", "Stage 1 correctness\nEuler gates pass",
     "2026-03-01", 5.82, "#2563eb"),
    ("2026-03-06", "CUDA backend", "opt004\nfirst GPU > CPU\n1.24x",
     "2026-03-01", 4.28, "#16a34a"),
    ("2026-03-07", "CUDA backend", "opt006\ncudaMemAdvise +\nshared memory",
     "2026-03-16", 5.55, "#16a34a"),
    ("2026-03-07", "CUDA backend", "opt007\ncoalesced z-fast\nlayout",
     "2026-03-15", 4.02, "#16a34a"),
    ("2026-03-08", "CUDA backend", "opt011 breakthrough\nprobe gather\n2.107x at 100^3",
     "2026-03-13", 6.70, "#059669"),
    ("2026-05-03", "CUDA backend", "Large-grid sweep\n100^3-500^3\ninterface wall found",
     "2026-04-29", 3.45, "#2563eb"),

    # Agentic optimization
    ("2026-03-06", "Agentic optimization", "Stage 2 swarm\nGateway, proposals,\niterations.json",
     "2026-03-01", 2.20, "#7c3aed"),
    ("2026-03-08", "Agentic optimization", "Freerun burst\n~30 commits\nopt005-opt015",
     "2026-03-03", 3.62, "#d97706"),
    ("2026-03-09", "Agentic optimization", "opt012-opt015\nmostly regressions,\nstrong bottleneck evidence",
     "2026-03-12", 2.48, "#f59e0b"),
    ("2026-03-15", "Agentic optimization", "Proposal committed\nPDF + graphics",
     "2026-03-25", 4.30, "#7c3aed"),

    # Cost / orchestration
    ("2026-03-24", "Cost / orchestration", "$460 cost shock\nunconstrained API freerun",
     "2026-03-19", 2.72, "#dc2626"),
    ("2026-03-24", "Cost / orchestration", "Subscription runner\nslots, security,\nsession management",
     "2026-03-30", 2.05, "#b91c1c"),

    # Advanced attempts; add detail so it does not look empty.
    ("2026-03-25", "Advanced attempts", "opt016_1\nboundary-plane\nsparse DMA",
     "2026-03-24", 1.35, "#0f766e"),
    ("2026-04-06", "Advanced attempts", "opt016_2-3\nstream sync races\nlazy gather instability",
     "2026-04-01", -0.68, "#0f766e"),
    ("2026-04-10", "Advanced attempts", "opt016_4-6\nphase guards +\nthreading issues",
     "2026-04-10", 1.47, "#0f766e"),
    ("2026-04-28", "Advanced attempts", "opt017_1\nmulti-GPU x-split\nGate 2 fail",
     "2026-04-20", -0.48, "#0f766e"),
    ("2026-04-29", "Advanced attempts", "opt017_3\nboundary-only DMA\narchitecture",
     "2026-04-23", 1.50, "#0f766e"),
    ("2026-04-30", "Advanced attempts", "opt020_1\nmulti-GPU energy\nexplosion",
     "2026-05-01", -0.58, "#0f766e"),
    ("2026-05-03", "Advanced attempts", "opt020_5\nhalo diagnostics\nnot a speedup win",
     "2026-05-04", 1.38, "#0f766e"),
]


SPANS = [
    ("2026-03-07", "2026-03-09", 2.82, 5.15, "#fde68a"),
    ("2026-03-25", "2026-04-10", 0.08, 0.62, "#ccfbf1"),
    ("2026-04-28", "2026-05-03", 0.08, 0.62, "#99f6e4"),
]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(22, 12.3))

    xmin = dt("2026-01-20")
    xmax = dt("2026-05-07")

    for label, y in LANES.items():
        ax.hlines(y, xmin, xmax, color="#e8edf4", lw=6, zorder=0)
        ax.text(dt("2026-01-17"), y, label, ha="right", va="center",
                fontsize=14.0, fontweight="bold", color="#334155")

    y_min, y_max = -1.10, 7.25
    for start, end, y0, y1, color in SPANS:
        ax.axvspan(dt(start), dt(end), ymin=(y0 - y_min) / (y_max - y_min),
                   ymax=(y1 - y_min) / (y_max - y_min), color=color,
                   alpha=0.42, lw=0, zorder=0)

    for date, lane, label, text_date, text_y, color in EVENTS:
        x = dt(date)
        y = LANES[lane]
        tx = dt(text_date)
        marker = "D" if "breakthrough" in label or "$460" in label else "o"
        size = 92 if marker == "D" else 60
        ax.scatter(x, y, s=size, marker=marker, color=color,
                   edgecolor="white", linewidth=1.2, zorder=4)
        ax.annotate(
            label,
            xy=(x, y),
            xytext=(tx, text_y),
            textcoords="data",
            ha="center",
            va="center",
            fontsize=10.0,
            color="#111827",
            bbox=dict(boxstyle="round,pad=0.26", fc="white",
                      ec="#cbd5e1", lw=0.8, alpha=0.96),
            arrowprops=dict(arrowstyle="-", color="#94a3b8", lw=0.9,
                            shrinkA=2, shrinkB=5),
            zorder=5,
        )

    ax.text(dt("2026-03-05"), 7.08,
            "Commit-derived project milestones; API-cost value from project notes/user context.",
            ha="left", va="top", fontsize=10.2, color="#64748b")

    ax.text(dt("2026-04-13"), 0.88,
            "Advanced attempts continued:\ninterface, boundary, and\nmulti-GPU correctness debugging.",
            ha="center", va="center", fontsize=10.8, color="#0f766e",
            bbox=dict(boxstyle="round,pad=0.28", fc="#f0fdfa", ec="#99f6e4", alpha=0.95))

    ax.set_xlim(xmin, xmax)
    ax.set_ylim(y_min, y_max)
    ax.set_yticks([])
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.tick_params(axis="x", labelsize=11.0)
    ax.grid(axis="x", color="#e5e7eb", lw=0.8)
    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.set_title("Final Project Development Timeline: Infrastructure, Breakthroughs, Cost, and Advanced Debugging",
                 fontsize=18, fontweight="bold", pad=20)

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(OUT_DIR / f"fig9_commit_timeline.{ext}",
                    bbox_inches="tight", dpi=190)
    plt.close(fig)
    print(f"Wrote {OUT_DIR / 'fig9_commit_timeline.png'}")


if __name__ == "__main__":
    main()
