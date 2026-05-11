#!/usr/bin/env python3
"""
Generate final-report figures from the large CPU/CUDA scaling sweep.

Input:
  results/large_scale_cpu_cuda_sweep_20260503.json

Outputs:
  results/plots/fig6_large_scaling.png/.pdf
  results/plots/fig7_kernel_fraction.png/.pdf
  results/plots/fig8_gpu_memory.png/.pdf
"""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


REPO = Path(__file__).resolve().parents[2]
FP_DIR = REPO
DEFAULT_INPUT = FP_DIR / "results" / "large_scale_cpu_cuda_sweep_20260503.json"
DEFAULT_OUT = FP_DIR / "results" / "plots"


def load_rows(path):
    data = json.loads(path.read_text())
    rows = []
    for row in data["sweep"]:
        cuda_ms = row.get("cuda", {}).get("openems_iter_ms_per_step")
        cpu = row.get("cpu_4core")
        cpu_ms = cpu.get("openems_iter_ms_per_step") if cpu else None
        if cuda_ms is None or cpu_ms is None:
            continue
        rows.append(row)
    return data, rows


def save(fig, out_dir, stem):
    out_dir.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(out_dir / f"{stem}.{ext}", bbox_inches="tight", dpi=180)
    plt.close(fig)


def plot_large_scaling(rows, out_dir):
    grids = [r["grid_n"] for r in rows]
    cpu_ms = [r["cpu_4core"]["openems_iter_ms_per_step"] for r in rows]
    cuda_ms = [r["cuda"]["openems_iter_ms_per_step"] for r in rows]
    speedup = [r["speedup_cuda_vs_cpu_4core_openems_iter"] for r in rows]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    ax = axes[0]
    ax.plot(grids, cpu_ms, "o-", color="#6b7280", lw=2, label="CPU, standard openEMS, 4-core")
    ax.plot(grids, cuda_ms, "s-", color="#2563eb", lw=2, label="CUDA opt011_1")
    ax.set_yscale("log")
    ax.set_xlabel("Grid dimension N for N^3 cavity")
    ax.set_ylabel("openEMS iteration time (ms/step)")
    ax.set_title("Large-grid solver timing")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1]
    ax.plot(grids, speedup, "o-", color="#059669", lw=2)
    ax.axhline(1.0, color="#6b7280", ls="--", lw=1.2, label="CPU parity")
    ax.axvspan(250, 300, color="#f59e0b", alpha=0.12, label="observed crossover")
    ax.set_xlabel("Grid dimension N for N^3 cavity")
    ax.set_ylabel("CUDA speedup vs 4-core CPU")
    ax.set_title("Speedup crosses below CPU at large N")
    ax.set_ylim(0, max(speedup) * 1.2)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)

    fig.suptitle("CPU vs CUDA scaling, 100^3-500^3", fontweight="bold")
    fig.tight_layout()
    save(fig, out_dir, "fig6_large_scaling")


def plot_kernel_fraction(rows, out_dir):
    grids = [r["grid_n"] for r in rows]
    kernel_ms = [r["cuda"]["kernel_subtotal_ms_per_step"] for r in rows]
    cuda_ms = [r["cuda"]["openems_iter_ms_per_step"] for r in rows]
    overhead_ms = [max(0.0, total - kernel) for total, kernel in zip(cuda_ms, kernel_ms)]
    fraction_pct = [100.0 * r["cuda_kernel_fraction_of_cuda_openems_iter"] for r in rows]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    ax = axes[0]
    ax.stackplot(grids, kernel_ms, overhead_ms,
                 labels=["CUDA voltage/current kernels", "interface + extension overhead"],
                 colors=["#22c55e", "#cbd5e1"], alpha=0.9)
    ax.set_yscale("log")
    ax.set_xlabel("Grid dimension N for N^3 cavity")
    ax.set_ylabel("CUDA openEMS iteration time (ms/step)")
    ax.set_title("Kernels become a small part of CUDA runtime")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="upper left")

    ax = axes[1]
    ax.plot(grids, fraction_pct, "o-", color="#dc2626", lw=2)
    ax.set_xlabel("Grid dimension N for N^3 cavity")
    ax.set_ylabel("Kernel subtotal / CUDA iteration time (%)")
    ax.set_title("Kernel fraction falls to about 2% at 500^3")
    ax.set_ylim(0, max(fraction_pct) * 1.25)
    ax.grid(alpha=0.3)

    fig.suptitle("The scaling wall is outside the stencil kernels", fontweight="bold")
    fig.tight_layout()
    save(fig, out_dir, "fig7_kernel_fraction")


def plot_gpu_memory(data, out_dir):
    rows = data["sweep"]
    grids = [r["grid_n"] for r in rows]
    est_gb = [r["estimated_arrays_gb"] for r in rows]
    sampled = []
    for r in rows:
        mb = r.get("cuda", {}).get("sampled_peak_used_mb")
        sampled.append(mb / 1024.0 if mb is not None else None)

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.plot(grids, est_gb, "o-", color="#2563eb", lw=2, label="estimated CUDA arrays")
    valid_x = [x for x, y in zip(grids, sampled) if y is not None]
    valid_y = [y for y in sampled if y is not None]
    ax.plot(valid_x, valid_y, "s-", color="#7c3aed", lw=2, label="sampled GPU memory used")
    ax.axhline(20475 / 1024.0, color="#dc2626", ls="--", lw=1.4, label="RTX 4000 Ada VRAM")
    ax.scatter([600], [15.55], marker="x", s=90, color="#dc2626", label="600^3 OOM during setup")
    ax.set_xlabel("Grid dimension N for N^3 cavity")
    ax.set_ylabel("Memory (GB)")
    ax.set_title("500^3 does not max out RTX 4000 Ada memory")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    save(fig, out_dir, "fig8_gpu_memory")


def main():
    parser = argparse.ArgumentParser(description="Generate large-scaling report plots")
    parser.add_argument("--input", default=DEFAULT_INPUT, type=Path)
    parser.add_argument("--out", default=DEFAULT_OUT, type=Path)
    args = parser.parse_args()

    data, rows = load_rows(args.input)
    plot_large_scaling(rows, args.out)
    plot_kernel_fraction(rows, args.out)
    plot_gpu_memory(data, args.out)
    print(f"Wrote large-scaling plots to {args.out}")


if __name__ == "__main__":
    main()
