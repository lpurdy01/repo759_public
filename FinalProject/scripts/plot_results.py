#!/usr/bin/env python3
"""
plot_results.py — Generate performance figures for the CUDA FDTD report.

Reads:
  results/iterations.json   — per-iteration benchmark data
  results/roofline.json     — hardware + stencil analysis
  results/hardware_specs.json

Produces (in results/plots/):
  fig1_speedup_progression.png/.pdf       — speedup over iterations
  fig2_timing_breakdown.png/.pdf          — stacked ms/step breakdown
  fig3_roofline.png/.pdf                  — roofline model

Usage:
    cd repo759_public
    python3 scripts/plot_results.py

    # Or with a custom output dir:
    python3 scripts/plot_results.py --out results/plots/
"""

import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")    # non-interactive backend — safe on Euler / WSL
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJ_DIR   = os.path.dirname(SCRIPT_DIR)
RESULTS    = os.path.join(PROJ_DIR, "results")
PLOTS_DIR  = os.path.join(RESULTS, "plots")


def load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


# ── Style ──────────────────────────────────────────────────────────────────────
COLORS = {
    "cuda":     "#2196F3",   # blue
    "cpu":      "#9E9E9E",   # grey
    "ceiling":  "#F44336",   # red
    "pcie":     "#FF9800",   # orange
    "h2d":      "#42A5F5",   # light blue
    "d2h":      "#1565C0",   # dark blue
    "volt":     "#66BB6A",   # green
    "curr":     "#2E7D32",   # dark green
    "overhead": "#BDBDBD",   # light grey
    "target":   "#9C27B0",   # purple
}

plt.rcParams.update({
    "font.size":        10,
    "axes.titlesize":   11,
    "axes.labelsize":   10,
    "legend.fontsize":  8,
    "figure.dpi":       150,
})


# ── Fig 1: Speedup Progression ────────────────────────────────────────────────

def plot_speedup_progression(iters: list, roofline: dict, out_dir: str):
    """Bar chart of CUDA ms/step and speedup — merged iterations + Phase 3 exploration."""
    merged   = [it for it in iters if it["status"] == "merged"     and it["cuda_ms_per_step"]]
    rejected = [it for it in iters if it["status"] == "not_merged" and it["cuda_ms_per_step"]]

    ceiling_ms   = roofline["theoretical_ceilings_100cube"]["device_dram_ceiling_ms_per_step"]
    target_ms    = roofline["theoretical_ceilings_100cube"]["managed_memory_target_ms_per_step"]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # ── Left: merged ms/step bars ─────────────────────────────────────────────
    ax = axes[0]
    m_labels  = [it["id"] for it in merged]
    m_cuda    = [it["cuda_ms_per_step"] for it in merged]
    m_cpu     = [it["cpu_ms_per_step"]  for it in merged]
    m_speedup = [it["speedup_vs_cpu"]   for it in merged]

    x = np.arange(len(m_labels))
    w = 0.35
    bars_cuda = ax.bar(x - w/2, m_cuda, w, color=COLORS["cuda"], label="CUDA ms/step (merged)", zorder=3)
    bars_cpu  = ax.bar(x + w/2, m_cpu,  w, color=COLORS["cpu"],  label="CPU ms/step", zorder=3, alpha=0.75)

    ax.axhline(y=ceiling_ms, color=COLORS["ceiling"], ls="--", lw=1.5,
               label=f"DRAM BW ceiling ({ceiling_ms:.2f} ms)")
    ax.axhline(y=target_ms, color=COLORS["target"], ls=":", lw=1.5,
               label=f"Managed-mem target ({target_ms:.1f} ms)")

    for bar, sp in zip(bars_cuda, m_speedup):
        color = COLORS["ceiling"] if sp < 1.0 else "black"
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.3,
                f"{sp:.2f}×", ha="center", va="bottom", fontsize=8, color=color, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(m_labels, rotation=15, ha="right")
    ax.set_ylabel("Time per step (ms)")
    ax.set_title("FDTD Step Time: CUDA vs CPU\n100³ grid, 1000 steps, RTX 4000 Ada")
    ax.legend(loc="upper right", fontsize=8)
    ax.set_ylim(0, max(m_cuda) * 1.3)
    ax.grid(axis="y", alpha=0.3, zorder=0)

    # ── Right: full trajectory incl. Phase 3 rejected attempts ───────────────
    ax = axes[1]
    # Merged points (solid line)
    ax.plot(range(len(m_labels)), m_speedup, "o-",
            color=COLORS["cuda"], lw=2, ms=8, zorder=5, label="Merged (main branch)")
    for xi, (lab, sp) in enumerate(zip(m_labels, m_speedup)):
        ax.annotate(f"{sp:.2f}×", (xi, sp), textcoords="offset points",
                    xytext=(0, 9), ha="center", fontsize=7.5)

    # Phase 3 rejected iterations — scatter at x = len(merged) + i
    if rejected:
        r_labels  = [it["id"] for it in rejected]
        r_speedup = [it["speedup_vs_cpu"] for it in rejected]
        x_off = len(m_labels)
        xs = range(x_off, x_off + len(r_labels))
        ax.scatter(xs, r_speedup, marker="x", s=120, color="#E53935", zorder=5,
                   label="Not merged (Phase 3 attempts)")
        ax.plot([len(m_labels)-1] + list(xs),
                [m_speedup[-1]] + r_speedup,
                "--", color="#E53935", lw=1, alpha=0.5)
        for xi, (lab, sp) in zip(xs, zip(r_labels, r_speedup)):
            ax.annotate(f"{lab}\n{sp:.2f}×", (xi, sp),
                        textcoords="offset points", xytext=(0, -22),
                        ha="center", fontsize=7, color="#B71C1C")
        all_labels = m_labels + r_labels
    else:
        all_labels = m_labels

    ax.axhline(y=1.0, color=COLORS["cpu"],     ls="--", lw=1.5, label="CPU parity (1.0×)")
    ax.axhline(y=4.6, color=COLORS["ceiling"], ls="--", lw=1.5, label="Theoretical ceiling (4.6×)")
    ax.axhline(y=2.107, color="#43A047",        ls=":",  lw=1.2, alpha=0.7,
               label="opt011_1 best (2.107×)")

    ax.axhspan(1.0, 5.5, alpha=0.04, color="green")
    ax.axhspan(0.0, 1.0, alpha=0.04, color="red")
    ax.text(0.02, 0.52, "GPU > CPU →", transform=ax.transAxes,
            fontsize=7, color="green", alpha=0.7)

    ax.set_xticks(range(len(all_labels)))
    ax.set_xticklabels(all_labels, rotation=15, ha="right", fontsize=8)
    ax.set_ylabel("Speedup vs CPU baseline")
    ax.set_title("Full Optimization Trajectory\n(merged + Phase 3 exploration attempts)")
    ax.set_ylim(0, 5.2)
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(alpha=0.3)

    plt.suptitle("CUDA FDTD Yee Solver — Performance Evolution (NVIDIA RTX 4000 Ada)",
                 fontsize=11, fontweight="bold")
    plt.tight_layout()
    _save(fig, out_dir, "fig1_speedup_progression")
    print(f"  [fig1] speedup progression saved")


# ── Fig 2: Timing Breakdown ───────────────────────────────────────────────────

def plot_timing_breakdown(iters: list, out_dir: str):
    """Stacked bar showing where time goes in each iteration."""

    data = []
    for it in iters:
        if it["status"] != "merged" or not it["cuda_ms_per_step"]:
            continue
        tb = it.get("timing_breakdown_ms") or {}
        total = it["cuda_ms_per_step"]
        # Support both explicit-copy naming (opt001-004) and UVM prefetch naming (opt005+)
        h2d   = tb.get("h2d_upload") or tb.get("prefetch_to_device") or 0
        volt  = tb.get("volt_kernel") or 0
        curr  = tb.get("curr_kernel") or 0
        d2h   = tb.get("d2h_download") or tb.get("prefetch_to_host") or 0
        accounted = h2d + volt + curr + d2h
        overhead = max(0, total - accounted)
        data.append({
            "id": it["id"], "total": total,
            "h2d": h2d, "volt": volt, "curr": curr, "d2h": d2h, "overhead": overhead,
        })

    if not data:
        print("  [fig2] no timing breakdown data; skipping")
        return

    labels   = [d["id"] for d in data]
    h2d_vals = np.array([d["h2d"]      for d in data])
    volt_vals= np.array([d["volt"]     for d in data])
    curr_vals= np.array([d["curr"]     for d in data])
    d2h_vals = np.array([d["d2h"]      for d in data])
    oh_vals  = np.array([d["overhead"] for d in data])
    total_ms = np.array([d["total"]    for d in data])

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    x = np.arange(len(labels))
    w = 0.5

    # ── Left: absolute ms/step ────────────────────────────────────────────────
    ax = axes[0]
    p1 = ax.bar(x, h2d_vals,  w, label="H→D upload",   color=COLORS["h2d"],      zorder=3)
    p2 = ax.bar(x, volt_vals, w, label="Volt kernel",   color=COLORS["volt"],     bottom=h2d_vals, zorder=3)
    p3 = ax.bar(x, curr_vals, w, label="Curr kernel",   color=COLORS["curr"],     bottom=h2d_vals+volt_vals, zorder=3)
    p4 = ax.bar(x, d2h_vals,  w, label="D→H download",  color=COLORS["d2h"],      bottom=h2d_vals+volt_vals+curr_vals, zorder=3)
    p5 = ax.bar(x, oh_vals,   w, label="Python/ext overhead", color=COLORS["overhead"],
                bottom=h2d_vals+volt_vals+curr_vals+d2h_vals, zorder=3)

    # Annotate total
    for xi, tot in enumerate(total_ms):
        ax.text(xi, tot + 0.15, f"{tot:.2f} ms", ha="center", va="bottom", fontsize=8)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, ha="right")
    ax.set_ylabel("Time per step (ms)")
    ax.set_title("Timing Breakdown per Iteration\n(absolute ms/step)")
    ax.legend(loc="upper right")
    ax.set_ylim(0, max(total_ms) * 1.25)
    ax.grid(axis="y", alpha=0.3, zorder=0)

    # ── Right: normalised % breakdown ─────────────────────────────────────────
    ax = axes[1]
    def pct(arr): return 100 * arr / total_ms

    ax.bar(x, pct(h2d_vals),  w, label="H→D upload",        color=COLORS["h2d"],      zorder=3)
    ax.bar(x, pct(volt_vals), w, label="Volt kernel",        color=COLORS["volt"],     bottom=pct(h2d_vals), zorder=3)
    ax.bar(x, pct(curr_vals), w, label="Curr kernel",        color=COLORS["curr"],     bottom=pct(h2d_vals+volt_vals), zorder=3)
    ax.bar(x, pct(d2h_vals),  w, label="D→H download",       color=COLORS["d2h"],      bottom=pct(h2d_vals+volt_vals+curr_vals), zorder=3)
    ax.bar(x, pct(oh_vals),   w, label="Python/ext overhead",color=COLORS["overhead"],
           bottom=pct(h2d_vals+volt_vals+curr_vals+d2h_vals), zorder=3)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, ha="right")
    ax.set_ylabel("% of total wall time")
    ax.set_title("Timing Breakdown (normalised)\nProgress toward eliminating PCIe overhead")
    ax.legend(loc="lower right")
    ax.set_ylim(0, 115)
    ax.axhline(y=100, color="black", lw=0.5, alpha=0.5)
    ax.grid(axis="y", alpha=0.3, zorder=0)

    # Annotate kernel fraction for opt004 (the most interesting)
    if len(data) >= 3:
        xi = len(data) - 1
        d = data[xi]
        kernel_pct = 100 * (d["volt"] + d["curr"]) / d["total"]
        ax.text(xi + 0.3, 50, f"Kernels:\n{kernel_pct:.0f}%", fontsize=7, color=COLORS["volt"])

    plt.suptitle("Where does the time go? — PCIe overhead reduction per iteration",
                 fontsize=11, fontweight="bold")
    plt.tight_layout()
    _save(fig, out_dir, "fig2_timing_breakdown")
    print(f"  [fig2] timing breakdown saved")


# ── Fig 3: Roofline ───────────────────────────────────────────────────────────

def plot_roofline(iters: list, roofline: dict, hw: dict, out_dir: str):
    """
    Roofline model showing measured performance vs hardware ceilings.

    X-axis: effective memory bandwidth utilised (GB/s) — easier to interpret
    than arithmetic intensity for this memory-bound kernel.
    Y-axis: achieved GFLOP/s.

    Ceilings drawn as horizontal lines.
    """
    gpu     = hw["gpu"]
    dram_bw = gpu["memory_bandwidth_gbps"]       # 360 GB/s
    pcie_bw = gpu["pcie_bandwidth_gbps_unidirectional"]  # 32 GB/s
    peak_fp32 = gpu["peak_fp32_tflops_base"] * 1000   # GFLOPS = 26700

    # Yee kernel AI (no L2 reuse, conservative)
    ai = roofline["yee_stencil_analysis"]["arithmetic_intensity_no_reuse_flop_per_byte"]  # 0.156

    # AI ceilings at each bandwidth level
    dram_ceiling_gflops = dram_bw * ai   # 360 × 0.156 = 56.2 GFLOP/s
    pcie_ceiling_gflops = pcie_bw * ai   # 32  × 0.156 = 5.0  GFLOP/s

    fig, axes = plt.subplots(1, 2, figsize=(15, 6), gridspec_kw={"width_ratios": [1.1, 1]})

    # ─── Left: roofline (AI on X, GFLOP/s on Y) — zoomed to show Yee kernel region ──
    ax = axes[0]

    # AI range zoomed to show both our kernel position and the ridge point clearly
    ai_range = np.logspace(-2, 3, 500)
    ax.loglog(ai_range, np.minimum(dram_bw * ai_range, peak_fp32),
              color=COLORS["ceiling"], lw=2.5, label=f"DRAM roof ({dram_bw:.0f} GB/s)")
    ax.loglog(ai_range, np.minimum(pcie_bw * ai_range, peak_fp32),
              color=COLORS["pcie"], lw=2, ls="--", label=f"PCIe roof ({pcie_bw:.0f} GB/s)")
    ax.axhline(y=peak_fp32, color="black", lw=1.5, ls="-", alpha=0.4,
               label=f"Compute peak ({peak_fp32/1000:.0f} TFLOP/s)")

    # Data points — stagger x slightly so labels don't overlap (AI is same for all)
    markers  = {"opt001_1": "v", "opt003_1": "s", "opt004_1": "o"}
    x_shifts = {"opt001_1": 0.75, "opt003_1": 1.0, "opt004_1": 1.35}  # multipliers on AI
    label_offsets = {"opt001_1": (-45, -12), "opt003_1": (8, 4), "opt004_1": (8, 4)}

    pa = roofline["per_iteration_analysis"]
    for it_id, m in pa.items():
        if it_id.startswith("_") or not isinstance(m, dict):
            continue
        gflops = m.get("achieved_gflops")
        if not gflops:
            continue
        ai_x = ai * x_shifts.get(it_id, 1.0)
        mk    = markers.get(it_id, "D")
        color = COLORS["cuda"] if it_id == "opt004_1" else COLORS["h2d"]
        ax.scatter(ai_x, gflops, marker=mk, s=160, color=color, zorder=5,
                   label=f"{it_id} ({gflops:.1f} GFLOP/s)")
        dx, dy = label_offsets.get(it_id, (8, 4))
        ax.annotate(f"{it_id}\n{gflops:.1f} GFLOP/s", (ai_x, gflops),
                    textcoords="offset points", xytext=(dx, dy), fontsize=8,
                    bbox=dict(boxstyle="round,pad=0.2", facecolor="white", alpha=0.7, lw=0))

    # Ridge point vertical line
    ridge = gpu["ridge_point_fp32_flop_per_byte"]
    ax.axvline(x=ridge, color="gray", ls=":", alpha=0.6, lw=1.2)
    ax.text(ridge * 1.08, 100, f"Ridge\n{ridge:.0f} FLOP/B",
            fontsize=8, color="gray", va="center")

    # Yee kernel AI band (no-reuse to with-reuse range)
    ai_reuse = roofline["yee_stencil_analysis"]["arithmetic_intensity_with_l2_reuse_flop_per_byte"]
    ax.axvspan(ai, ai_reuse, alpha=0.12, color="purple", zorder=0)
    ax.axvline(x=ai, color="purple", ls=":", alpha=0.7, lw=1.5)
    ax.text(ai * 1.05, 0.8, f"Yee AI\n{ai:.3f}–{ai_reuse:.3f}\nFLOP/B",
            fontsize=8, color="purple", va="bottom")

    ax.set_xlabel("Arithmetic Intensity (FLOP/byte)", fontsize=10)
    ax.set_ylabel("Performance (GFLOP/s)", fontsize=10)
    ax.set_title("Roofline Model\nRTX 4000 Ada — FDTD Yee Kernel", fontsize=11)
    ax.legend(loc="lower right", fontsize=8)
    ax.grid(True, which="both", alpha=0.2)
    ax.set_xlim(5e-3, 1e3)
    ax.set_ylim(0.3, peak_fp32 * 2)

    # ─── Right: bandwidth utilisation per iteration (separate panels for PCIe vs device) ─
    ax = axes[1]

    merged_ids       = []
    device_kernel_gbps = []
    pcie_upload_bws  = []
    pcie_download_bws= []

    for it in iters:
        if it["status"] != "merged" or not it["cuda_ms_per_step"]:
            continue
        it_id = it["id"]
        merged_ids.append(it_id)
        pa_it = pa.get(it_id, {})
        device_kernel_gbps.append(pa_it.get("device_kernel_gbps") or 0)
        pcie_upload_bws.append(pa_it.get("effective_h2d_gbps") or
                                pa_it.get("effective_pcie_gbps") or 0)
        pcie_download_bws.append(pa_it.get("effective_d2h_gbps") or 0)

    x = np.arange(len(merged_ids))
    w = 0.24

    bars_h2d = ax.bar(x - w, pcie_upload_bws,   w, label="PCIe H→D (GB/s)", color=COLORS["h2d"], zorder=3)
    bars_d2h = ax.bar(x,     pcie_download_bws, w, label="PCIe D→H (GB/s)", color=COLORS["d2h"], zorder=3)
    bars_dev = ax.bar(x + w, device_kernel_gbps, w, label="Device DRAM (GB/s, est.)", color=COLORS["volt"], zorder=3)

    # Reference lines
    ax.axhline(y=pcie_bw, color=COLORS["pcie"], ls="--", lw=1.5,
               label=f"PCIe 4.0 peak ({pcie_bw:.0f} GB/s)")
    ax.axhline(y=dram_bw, color=COLORS["ceiling"], ls="--", lw=1.5,
               label=f"Device DRAM peak ({dram_bw:.0f} GB/s)")

    # Value labels on bars
    for bars in (bars_h2d, bars_d2h, bars_dev):
        for bar in bars:
            h = bar.get_height()
            if h > 2:
                ax.text(bar.get_x() + bar.get_width()/2, h + 1.5,
                        f"{h:.0f}", ha="center", va="bottom", fontsize=7.5, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(merged_ids, rotation=15, ha="right", fontsize=9)
    ax.set_ylabel("Memory Bandwidth (GB/s)", fontsize=10)
    ax.set_title("Memory Bandwidth per Iteration\n(PCIe measured, device DRAM estimated)", fontsize=11)
    ax.legend(loc="upper left", fontsize=8)
    ax.set_ylim(0, dram_bw * 1.15)
    ax.grid(axis="y", alpha=0.3, zorder=0)

    ax.text(0.97, 0.55, "Device DRAM\nESTIMATED\n(ncu pending)",
            transform=ax.transAxes, fontsize=8, ha="right", va="center",
            color="#888",
            bbox=dict(boxstyle="round,pad=0.4", facecolor="lightyellow", alpha=0.9, lw=0.5))

    plt.suptitle("Memory Bandwidth Analysis — RTX 4000 Ada (360 GB/s DRAM, 32 GB/s PCIe)",
                 fontsize=12, fontweight="bold")
    plt.tight_layout()
    _save(fig, out_dir, "fig3_roofline")
    print(f"  [fig3] roofline saved")


# ── Fig 4: Gate 4 Scaling ────────────────────────────────────────────────────

def plot_scaling(iters: list, out_dir: str):
    """Line plot of CUDA vs CPU ms/step across grid sizes for iterations with gate4 data."""
    scale_iters = [it for it in iters if it.get("gate4_scaling")]
    if not scale_iters:
        print("  [fig4] no gate4_scaling data; skipping")
        return

    sizes = [50, 100, 200]
    size_labels = ["50³", "100³", "200³"]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    # ── Left: ms/step vs grid size ────────────────────────────────────────────
    ax = axes[0]
    palette = ["#1565C0", "#2196F3", "#64B5F6", "#E53935", "#FF7043"]
    cpu_plotted = False
    for i, it in enumerate(scale_iters):
        g4 = it["gate4_scaling"]
        cuda_vals = [g4.get(str(s), {}).get("cuda_ms") or g4.get(s, {}).get("cuda_ms") for s in sizes]
        cpu_vals  = [g4.get(str(s), {}).get("cpu_ms")  or g4.get(s, {}).get("cpu_ms")  for s in sizes]
        if any(v is None for v in cuda_vals):
            continue
        color = palette[i % len(palette)]
        style = "-" if it["status"] == "merged" else "--"
        ax.plot(size_labels, cuda_vals, style + "o", color=color, lw=2, ms=7,
                label=f"{it['id']} CUDA" + ("" if it["status"]=="merged" else " (not merged)"))
        if not cpu_plotted:
            ax.plot(size_labels, cpu_vals, "-s", color=COLORS["cpu"], lw=1.5, ms=5,
                    alpha=0.7, label="CPU baseline")
            cpu_plotted = True

    ax.set_xlabel("Grid size")
    ax.set_ylabel("ms / step")
    ax.set_title("Gate 4 Scaling: ms/step vs Grid Size")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    ax.set_yscale("log")

    # ── Right: speedup vs grid size ───────────────────────────────────────────
    ax = axes[1]
    for i, it in enumerate(scale_iters):
        g4 = it["gate4_scaling"]
        spd_vals = [g4.get(str(s), {}).get("speedup") or g4.get(s, {}).get("speedup") for s in sizes]
        if any(v is None for v in spd_vals):
            continue
        color = palette[i % len(palette)]
        style = "-" if it["status"] == "merged" else "--"
        ax.plot(size_labels, spd_vals, style + "o", color=color, lw=2, ms=7,
                label=f"{it['id']}" + ("" if it["status"]=="merged" else " (not merged)"))

    ax.axhline(y=1.0, color=COLORS["cpu"], ls="--", lw=1.5, label="CPU parity (1.0×)")
    ax.axhspan(1.0, 25.0, alpha=0.04, color="green")
    ax.axhspan(0.0, 1.0,  alpha=0.04, color="red")
    ax.set_xlabel("Grid size")
    ax.set_ylabel("Speedup vs CPU")
    ax.set_title("Gate 4 Scaling: Speedup vs Grid Size")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    plt.suptitle("Gate 4 Scaling — How speedup changes with problem size",
                 fontsize=11, fontweight="bold")
    plt.tight_layout()
    _save(fig, out_dir, "fig4_gate4_scaling")
    print(f"  [fig4] gate4 scaling saved")


# ── Save helper ───────────────────────────────────────────────────────────────

def _save(fig, out_dir: str, name: str):
    os.makedirs(out_dir, exist_ok=True)
    for ext in ("png", "pdf"):
        path = os.path.join(out_dir, f"{name}.{ext}")
        fig.savefig(path, bbox_inches="tight", dpi=150)
    plt.close(fig)


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="Generate FDTD CUDA performance plots")
    p.add_argument("--out", default=PLOTS_DIR,
                   help="Output directory for plots (default: results/plots/)")
    p.add_argument("--iterations", default=os.path.join(RESULTS, "iterations.json"))
    p.add_argument("--roofline",   default=os.path.join(RESULTS, "roofline.json"))
    p.add_argument("--hardware",   default=os.path.join(RESULTS, "hardware_specs.json"))
    args = p.parse_args()

    for path in (args.iterations, args.roofline, args.hardware):
        if not os.path.exists(path):
            print(f"ERROR: {path} not found", file=sys.stderr)
            sys.exit(1)

    iters    = load_json(args.iterations)
    roofline = load_json(args.roofline)
    hw       = load_json(args.hardware)

    print(f"Loaded {len(iters)} iterations")
    print(f"GPU: {hw['gpu']['name']}")
    print(f"Generating plots → {args.out}")

    plot_speedup_progression(iters, roofline, args.out)
    plot_timing_breakdown(iters, args.out)
    plot_roofline(iters, roofline, hw, args.out)
    plot_scaling(iters, args.out)

    print(f"\nAll plots written to {args.out}")


if __name__ == "__main__":
    main()
