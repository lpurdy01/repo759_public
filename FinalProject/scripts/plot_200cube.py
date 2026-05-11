#!/usr/bin/env python3
"""
plot_200cube.py — 200³ scaling perspective plot.

Shows why Phase 3 matters: at 200³ the GPU bottleneck is extension-path
overhead, not kernels. Kernels alone could give 20× speedup; Phase 3
is trying to close that gap.
"""
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJ_DIR   = os.path.dirname(SCRIPT_DIR)
RESULTS    = os.path.join(PROJ_DIR, "results")
PLOTS_DIR  = os.path.join(RESULTS, "plots")

COLORS = {
    "merged":   "#2196F3",
    "rejected": "#E53935",
    "cpu":      "#9E9E9E",
    "kernel":   "#66BB6A",
    "ceiling":  "#F44336",
}

plt.rcParams.update({"font.size": 10, "axes.titlesize": 11, "figure.dpi": 150})

def main():
    iters = json.load(open(os.path.join(RESULTS, "iterations.json")))

    # Collect iterations with 200³ data in chronological order
    ORDER = ["opt008_1", "opt011_1", "opt012_1", "opt013_1", "opt015_1"]
    iter_map = {it["id"]: it for it in iters}
    entries = []
    for eid in ORDER:
        it = iter_map.get(eid)
        if not it:
            continue
        g4 = it.get("gate4_scaling", {})
        v200 = g4.get("200") or g4.get(200)
        if not v200:
            continue
        entries.append({
            "id":       it["id"],
            "status":   it["status"],
            "cuda_ms":  v200["cuda_ms"],
            "cpu_ms":   v200["cpu_ms"],
            "speedup":  v200["speedup"],
        })

    if not entries:
        print("No 200³ data found"); sys.exit(1)

    print(f"Found {len(entries)} iterations with 200³ data:")
    for e in entries:
        print(f"  {e['id']:12s}  {e['cuda_ms']:7.1f} ms  {e['speedup']:.3f}×  [{e['status']}]")

    labels   = [e["id"]     for e in entries]
    cuda_ms  = [e["cuda_ms"] for e in entries]
    cpu_ms   = [e["cpu_ms"]  for e in entries]
    speedups = [e["speedup"] for e in entries]
    statuses = [e["status"]  for e in entries]

    bar_colors = [COLORS["merged"] if s == "merged" else COLORS["rejected"] for s in statuses]
    x = np.arange(len(labels))
    w = 0.32

    # --- kernel-only ceiling at 200³ ---
    # From Gate 4 discovery: kernels = 5.105ms, CPU = 104.301ms → ceiling = 20.4×
    kernel_ceiling_speedup = 20.4
    kernel_only_ms = 5.105  # GPU kernel time at 200³

    fig, axes = plt.subplots(1, 2, figsize=(14, 5.5))

    # ── Left: ms/step at 200³ ──────────────────────────────────────────────────
    ax = axes[0]
    bars_cuda = ax.bar(x - w/2, cuda_ms, w, color=bar_colors, zorder=3,
                       label="_nolegend_")
    bars_cpu  = ax.bar(x + w/2, cpu_ms,  w, color=COLORS["cpu"], alpha=0.6, zorder=3,
                       label="CPU baseline (~104 ms)")
    ax.axhline(y=kernel_only_ms, color=COLORS["kernel"], ls="--", lw=1.8,
               label=f"GPU kernels only ({kernel_only_ms:.1f} ms — ceiling if zero overhead)")

    # Annotate each CUDA bar with speedup
    for bar, sp, st in zip(bars_cuda, speedups, statuses):
        color = "white" if st == "merged" else "white"
        ax.text(bar.get_x() + bar.get_width()/2,
                bar.get_height() / 2,
                f"{sp:.2f}×", ha="center", va="center",
                fontsize=8.5, color="white", fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=9)
    ax.set_ylabel("ms / step  (200³ grid)")
    ax.set_title("200³ Wall Time per Step\nCUDA vs CPU (lower = better)")
    ax.set_ylim(0, max(cpu_ms) * 1.2)
    ax.grid(axis="y", alpha=0.3, zorder=0)

    # Custom legend
    legend_handles = [
        mpatches.Patch(color=COLORS["merged"],   label="CUDA merged to main"),
        mpatches.Patch(color=COLORS["rejected"],  label="CUDA not merged (Phase 3)"),
        mpatches.Patch(color=COLORS["cpu"], alpha=0.6, label="CPU baseline"),
        plt.Line2D([0],[0], color=COLORS["kernel"], ls="--", lw=1.8,
                   label=f"Kernel-only floor ({kernel_only_ms:.1f} ms = {kernel_ceiling_speedup:.0f}× ceiling)"),
    ]
    ax.legend(handles=legend_handles, fontsize=8, loc="upper right")

    # Annotate the gap between kernel floor and best CUDA
    best_cuda = min(cuda_ms)
    ax.annotate("",
        xy=(len(labels)-0.5, kernel_only_ms),
        xytext=(len(labels)-0.5, best_cuda),
        arrowprops=dict(arrowstyle="<->", color="#555", lw=1.5))
    gap = best_cuda - kernel_only_ms
    ax.text(len(labels)-0.3, (kernel_only_ms + best_cuda)/2,
            f"Extension\noverhead\n{gap:.0f} ms",
            fontsize=7.5, color="#555", va="center")

    # ── Right: speedup at 200³ + trajectory ───────────────────────────────────
    ax = axes[1]

    # Bars
    bars_spd = ax.bar(x, speedups, w*1.5, color=bar_colors, zorder=3)
    ax.axhline(y=1.0, color=COLORS["cpu"], ls="--", lw=1.5, label="CPU parity (1.0×)")
    ax.axhline(y=kernel_ceiling_speedup, color=COLORS["kernel"], ls="--", lw=1.8,
               label=f"Kernel-only ceiling ({kernel_ceiling_speedup:.0f}×)")

    # Annotate
    for bar, sp in zip(bars_spd, speedups):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.2,
                f"{sp:.2f}×", ha="center", va="bottom", fontsize=9, fontweight="bold")

    ax.axhspan(1.0, kernel_ceiling_speedup + 2, alpha=0.03, color="green")
    ax.axhspan(0.0, 1.0, alpha=0.04, color="red")

    # Annotate ceiling gap
    ax.annotate("",
        xy=(len(labels)-0.5, kernel_ceiling_speedup),
        xytext=(len(labels)-0.5, max(speedups) + 0.2),
        arrowprops=dict(arrowstyle="->", color="#555", lw=1.2, linestyle="dashed"))
    ax.text(len(labels)-0.3, (kernel_ceiling_speedup + max(speedups))/2 + 1,
            f"{kernel_ceiling_speedup:.0f}× ceiling\n(kernel-only)",
            fontsize=7.5, color=COLORS["kernel"], va="center")

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=9)
    ax.set_ylabel("Speedup vs CPU  (200³ grid)")
    ax.set_title("200³ Speedup per Iteration\nPhase 3 targeting this gap")
    ax.set_ylim(0, kernel_ceiling_speedup * 1.25)
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(axis="y", alpha=0.3, zorder=0)

    plt.suptitle(
        "Why Phase 3 Matters — 200³ Grid Performance\n"
        "Real EM simulations (hours of compute) live at this scale and larger",
        fontsize=11, fontweight="bold"
    )
    plt.tight_layout()

    os.makedirs(PLOTS_DIR, exist_ok=True)
    for ext in ("png", "pdf"):
        path = os.path.join(PLOTS_DIR, f"fig5_200cube_scaling.{ext}")
        fig.savefig(path, bbox_inches="tight", dpi=150)
        print(f"  Saved {path}")
    plt.close(fig)
    print("Done.")

if __name__ == "__main__":
    main()
