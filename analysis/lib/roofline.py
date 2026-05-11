"""
Roofline model visualization for CUDA kernel performance analysis.

The roofline model is the standard framework for reasoning about whether a kernel
is memory-bound or compute-bound:

  - Y axis: Attainable performance (GFLOPS)
  - X axis: Arithmetic intensity (FLOP/byte)
  - Memory bandwidth ceiling: y = bandwidth × x  (sloped line)
  - Compute ceiling: y = peak_GFLOPS            (flat line)
  - Ridge point: intersection of the two ceilings

Kernels plotted below both ceilings indicate either:
  - Inefficient use of compute resources (sparse work, branches, warp divergence)
  - Inefficient memory access patterns (non-coalesced, cache misses)
  - Launch overhead dominating for small inputs

Usage:
    from lib.roofline import RooflinePlot
    from lib.gpu_specs import GPU_SPECS

    specs = GPU_SPECS["a100_40gb"]
    plot = RooflinePlot(gpu_specs=specs, dtype="float32")

    # Add kernels: (label, arithmetic_intensity, achieved_gflops, achieved_bandwidth_gbps)
    plot.add_kernel("matmul n=1024 bd=16", ai=16.0, gflops=9500, bw_gbps=None)
    plot.add_kernel("reduce N=2^30", ai=0.25, gflops=None, bw_gbps=350)
    plot.add_theoretical("matmul tiled bd=16", ai=16.0, color="blue")

    plot.save("roofline.png")
    plot.save("roofline.pdf")
"""

import math
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")  # non-interactive backend for cluster/agent use
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np


# ---------------------------------------------------------------------------
# Color palette (colorblind-friendly, distinguishable when printed)
# ---------------------------------------------------------------------------

PALETTE = [
    "#1f77b4",  # blue
    "#ff7f0e",  # orange
    "#2ca02c",  # green
    "#d62728",  # red
    "#9467bd",  # purple
    "#8c564b",  # brown
    "#e377c2",  # pink
    "#7f7f7f",  # gray
    "#bcbd22",  # yellow-green
    "#17becf",  # cyan
]


@dataclass
class KernelPoint:
    """A kernel plotted on the roofline."""
    label: str
    arithmetic_intensity: float      # FLOP/byte (x-axis)
    achieved_gflops: Optional[float] # GFLOPS (y-axis); if None, derived from bw
    achieved_bw_gbps: Optional[float]  # GB/s; used to place on memory line if no gflops
    color: str = ""
    marker: str = "o"
    is_theoretical: bool = False     # draw as a star/diamond instead of circle
    annotation: str = ""             # extra text for annotation


@dataclass
class RooflinePlot:
    """
    Roofline model figure builder.

    Build up kernels with add_kernel(), then call save() or show().
    """
    gpu_specs: dict
    dtype: str = "float32"           # affects which compute ceiling is shown
    title: str = ""
    figsize: Tuple[int, int] = (10, 7)

    # Internal state
    _kernels: List[KernelPoint] = field(default_factory=list)
    _color_idx: int = 0

    def __post_init__(self):
        self._kernels = []
        self._color_idx = 0

    # ─── Peak limits ──────────────────────────────────────────────────────

    @property
    def peak_bw_gbps(self) -> float:
        return self.gpu_specs["memory_bandwidth_gbps"]

    @property
    def peak_gflops(self) -> float:
        dtype = self.dtype
        if dtype in ("float64", "double"):
            return self.gpu_specs["peak_fp64_tflops"] * 1000
        elif dtype in ("int32", "int"):
            return self.gpu_specs["peak_int32_tops"] * 1000
        return self.gpu_specs["peak_fp32_tflops"] * 1000

    @property
    def ridge_point(self) -> float:
        """Arithmetic intensity at which compute and memory ceilings intersect."""
        return self.peak_gflops / self.peak_bw_gbps

    # ─── Kernel registration ──────────────────────────────────────────────

    def add_kernel(
        self,
        label: str,
        ai: float,
        gflops: Optional[float] = None,
        bw_gbps: Optional[float] = None,
        color: str = "",
        marker: str = "o",
        annotation: str = "",
    ):
        """
        Add a kernel measurement to the plot.

        Provide either gflops (if compute throughput is known from ncu FLOP counters)
        or bw_gbps (if only bandwidth is measured), or both.

        If only bw_gbps is provided, GFLOPS is computed as ai × bw_gbps.
        """
        if not color:
            color = PALETTE[self._color_idx % len(PALETTE)]
            self._color_idx += 1

        achieved_gflops = gflops
        if achieved_gflops is None and bw_gbps is not None:
            achieved_gflops = ai * bw_gbps  # place on memory roof

        self._kernels.append(KernelPoint(
            label=label,
            arithmetic_intensity=ai,
            achieved_gflops=achieved_gflops,
            achieved_bw_gbps=bw_gbps,
            color=color,
            marker=marker,
            is_theoretical=False,
            annotation=annotation,
        ))

    def add_theoretical(
        self,
        label: str,
        ai: float,
        color: str = "",
        annotation: str = "",
    ):
        """
        Add a theoretical maximum point (star marker) for a kernel configuration.

        The y-value is the roofline ceiling at the given AI.
        """
        if not color:
            color = PALETTE[self._color_idx % len(PALETTE)]
            self._color_idx += 1

        # Roofline ceiling at this AI
        mem_ceil = self.peak_bw_gbps * ai
        comp_ceil = self.peak_gflops
        gflops = min(mem_ceil, comp_ceil)

        self._kernels.append(KernelPoint(
            label=f"{label} (theoretical max)",
            arithmetic_intensity=ai,
            achieved_gflops=gflops,
            achieved_bw_gbps=None,
            color=color,
            marker="*",
            is_theoretical=True,
            annotation=annotation,
        ))

    # ─── Plotting ─────────────────────────────────────────────────────────

    def build(self) -> plt.Figure:
        """Build and return the matplotlib Figure."""
        fig, ax = plt.subplots(figsize=self.figsize)

        # ── Determine axis limits ────────────────────────────────────────
        all_ai = [k.arithmetic_intensity for k in self._kernels] + [self.ridge_point]
        ai_min = max(0.01, min(all_ai) * 0.3)
        ai_max = max(all_ai) * 4.0

        # Clamp to at least [0.01, 100] for aesthetics
        ai_min = min(ai_min, 0.01)
        ai_max = max(ai_max, 100.0)

        all_gflops = [k.achieved_gflops for k in self._kernels if k.achieved_gflops]
        gflops_min = min(all_gflops, default=1.0) * 0.1
        gflops_max = self.peak_gflops * 3.0

        # ── Roofline curves ──────────────────────────────────────────────
        ai_range = np.logspace(math.log10(ai_min), math.log10(ai_max), 500)

        # Memory bandwidth roof: GFLOPS = BW × AI
        memory_roof = self.peak_bw_gbps * ai_range
        # Clamped at compute roof
        total_roof = np.minimum(memory_roof, self.peak_gflops)

        ax.loglog(ai_range, total_roof, "k-", linewidth=2.5, label="_nolegend_", zorder=2)

        # ── Dashed ceiling lines ─────────────────────────────────────────
        # Horizontal compute ceiling
        ax.axhline(y=self.peak_gflops, color="dimgray", linestyle="--",
                   linewidth=1.2, alpha=0.7, zorder=1)
        ax.text(ai_max * 0.9, self.peak_gflops * 1.05,
                f"Peak {self.dtype}: {self.peak_gflops/1000:.1f} TFLOPS",
                ha="right", va="bottom", fontsize=8, color="dimgray")

        # Sloped memory bandwidth ceiling (before ridge)
        ai_before_ridge = ai_range[ai_range < self.ridge_point]
        if len(ai_before_ridge):
            ax.loglog(ai_before_ridge, self.peak_bw_gbps * ai_before_ridge,
                      color="steelblue", linestyle="--", linewidth=1.2, alpha=0.7, zorder=1)

        # ── Ridge point marker ───────────────────────────────────────────
        ax.axvline(x=self.ridge_point, color="gray", linestyle=":", linewidth=1,
                   alpha=0.6, zorder=1)
        ax.text(self.ridge_point * 1.05, gflops_min * 2,
                f"Ridge: {self.ridge_point:.1f} FLOP/B",
                va="bottom", fontsize=8, color="gray")

        # ── Bandwidth annotation ─────────────────────────────────────────
        mid_ai = math.exp((math.log(ai_min) + math.log(self.ridge_point)) / 2)
        mid_gflops = self.peak_bw_gbps * mid_ai
        angle = math.degrees(math.atan(math.log10(self.peak_gflops / gflops_min)
                                       / math.log10(self.ridge_point / ai_min)))
        ax.text(mid_ai, mid_gflops * 0.55,
                f"{self.peak_bw_gbps:.0f} GB/s",
                ha="center", va="top", fontsize=8, color="steelblue",
                rotation=min(angle, 45))

        # ── Kernel points ────────────────────────────────────────────────
        for kp in self._kernels:
            if kp.achieved_gflops is None:
                continue
            size = 200 if kp.is_theoretical else 120
            zorder = 5 if not kp.is_theoretical else 4
            ax.scatter(kp.arithmetic_intensity, kp.achieved_gflops,
                       color=kp.color, marker=kp.marker, s=size,
                       edgecolors="black", linewidths=0.7,
                       label=kp.label, zorder=zorder)

            # Efficiency annotation: % of roofline ceiling
            ceil = min(self.peak_bw_gbps * kp.arithmetic_intensity, self.peak_gflops)
            eff = (kp.achieved_gflops / ceil * 100) if ceil > 0 else 0
            txt = f"{eff:.0f}%"
            if kp.annotation:
                txt += f"\n{kp.annotation}"
            ax.annotate(txt,
                        xy=(kp.arithmetic_intensity, kp.achieved_gflops),
                        xytext=(5, 5), textcoords="offset points",
                        fontsize=7, color=kp.color)

        # ── Shaded regions ───────────────────────────────────────────────
        # Memory-bound region
        ax.axvspan(ai_min, self.ridge_point, alpha=0.04, color="steelblue",
                   label="_nolegend_")
        # Compute-bound region
        ax.axvspan(self.ridge_point, ai_max, alpha=0.04, color="coral",
                   label="_nolegend_")
        ax.text(ai_min * 2, gflops_max * 0.5, "Memory\nbound",
                fontsize=9, color="steelblue", alpha=0.7)
        ax.text(ai_max * 0.3, gflops_max * 0.5, "Compute\nbound",
                fontsize=9, color="coral", alpha=0.7)

        # ── Labels and formatting ────────────────────────────────────────
        ax.set_xlabel("Arithmetic Intensity (FLOP / byte)", fontsize=11)
        ax.set_ylabel("Attainable Performance (GFLOPS)", fontsize=11)

        gpu_name = self.gpu_specs.get("full_name", "GPU")
        title = self.title or f"Roofline Model — {gpu_name} ({self.dtype})"
        ax.set_title(title, fontsize=12, fontweight="bold")

        ax.set_xlim(ai_min, ai_max)
        ax.set_ylim(gflops_min, gflops_max)
        ax.grid(True, which="both", linestyle=":", alpha=0.4)

        # Legend (excluding roofline line and shaded regions)
        handles, labels = ax.get_legend_handles_labels()
        real = [(h, l) for h, l in zip(handles, labels) if not l.startswith("_")]
        if real:
            ax.legend(*zip(*real), loc="upper left", fontsize=8,
                      framealpha=0.9, edgecolor="gray")

        plt.tight_layout()
        return fig

    def save(self, filepath: str, dpi: int = 150):
        """Build and save the figure."""
        fig = self.build()
        fig.savefig(filepath, dpi=dpi, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved roofline plot: {filepath}")

    def show(self):
        """Build and display interactively."""
        fig = self.build()
        plt.show()
        plt.close(fig)


# ---------------------------------------------------------------------------
# Convenience: bandwidth utilization bar chart
# ---------------------------------------------------------------------------

def plot_bandwidth_utilization(
    kernels: list,  # list of (label, achieved_gbps, peak_gbps)
    output_path: str,
    title: str = "Memory Bandwidth Utilization",
    figsize: Tuple[int, int] = (10, 5),
):
    """
    Bar chart showing achieved vs peak memory bandwidth per kernel.

    Args:
        kernels: List of (label, achieved_gbps, peak_gbps) tuples
        output_path: Where to save the figure
    """
    fig, ax = plt.subplots(figsize=figsize)

    labels = [k[0] for k in kernels]
    achieved = [k[1] for k in kernels]
    peaks = [k[2] for k in kernels]
    efficiencies = [a / p * 100 for a, p in zip(achieved, peaks)]

    x = np.arange(len(labels))
    width = 0.35

    bars_achieved = ax.bar(x - width / 2, achieved, width,
                           label="Achieved", color=PALETTE[0], alpha=0.85)
    bars_peak = ax.bar(x + width / 2, peaks, width,
                       label="Peak", color="lightgray", alpha=0.85,
                       edgecolor="dimgray")

    # Efficiency labels on achieved bars
    for bar, eff in zip(bars_achieved, efficiencies):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 2,
                f"{eff:.0f}%", ha="center", va="bottom", fontsize=8)

    ax.set_xlabel("Kernel", fontsize=11)
    ax.set_ylabel("Memory Bandwidth (GB/s)", fontsize=11)
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=9)
    ax.legend(fontsize=9)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved bandwidth chart: {output_path}")


# ---------------------------------------------------------------------------
# Convenience: occupancy bar chart
# ---------------------------------------------------------------------------

def plot_occupancy(
    kernels: list,  # list of (label, occupancy_pct, limiting_factor)
    output_path: str,
    title: str = "Theoretical CUDA Occupancy",
    figsize: Tuple[int, int] = (10, 5),
):
    """
    Bar chart of occupancy % per kernel configuration, colored by limiting factor.
    """
    factor_colors = {
        "threads": PALETTE[0],
        "shared_memory": PALETTE[1],
        "registers": PALETTE[2],
        "block_limit": PALETTE[3],
    }
    default_color = PALETTE[7]

    fig, ax = plt.subplots(figsize=figsize)
    labels = [k[0] for k in kernels]
    occs = [k[1] for k in kernels]
    factors = [k[2] if len(k) > 2 else "" for k in kernels]

    colors = [factor_colors.get(f, default_color) for f in factors]
    bars = ax.bar(range(len(labels)), occs, color=colors, alpha=0.85, edgecolor="black")

    for bar, occ in zip(bars, occs):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                f"{occ:.0f}%", ha="center", va="bottom", fontsize=9)

    ax.axhline(y=100, color="red", linestyle="--", linewidth=1, alpha=0.5,
               label="100% (theoretical max)")
    ax.set_ylim(0, 115)
    ax.set_xlabel("Kernel Configuration", fontsize=11)
    ax.set_ylabel("Theoretical Occupancy (%)", fontsize=11)
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=9)

    # Legend for limiting factors
    legend_patches = [mpatches.Patch(color=c, label=f.replace("_", " ").title())
                      for f, c in factor_colors.items()]
    legend_patches.append(mpatches.Patch(color=default_color, label="Other"))
    ax.legend(handles=legend_patches, title="Limiting Factor", fontsize=8, loc="upper right")
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved occupancy chart: {output_path}")


# ---------------------------------------------------------------------------
# Convenience: SM throughput comparison
# ---------------------------------------------------------------------------

def plot_throughput_comparison(
    data: list,  # list of (label, sm_pct, dram_pct)
    output_path: str,
    title: str = "Speed of Light Throughput",
    figsize: Tuple[int, int] = (10, 5),
):
    """
    Grouped bar chart showing SM and DRAM % of peak per kernel.

    This is the key "CUDA calculator" style view: tells you immediately
    whether each kernel is using compute or memory bandwidth efficiently.
    """
    fig, ax = plt.subplots(figsize=figsize)

    labels = [d[0] for d in data]
    sm_pct = [d[1] for d in data]
    dram_pct = [d[2] for d in data]

    x = np.arange(len(labels))
    width = 0.35

    ax.bar(x - width / 2, sm_pct, width, label="SM Throughput",
           color=PALETTE[2], alpha=0.85)
    ax.bar(x + width / 2, dram_pct, width, label="DRAM Throughput",
           color=PALETTE[0], alpha=0.85)

    ax.axhline(y=80, color="orange", linestyle="--", linewidth=1, alpha=0.7,
               label="80% threshold")

    for i, (sm, dr) in enumerate(zip(sm_pct, dram_pct)):
        ax.text(i - width / 2, sm + 0.5, f"{sm:.0f}%",
                ha="center", va="bottom", fontsize=7)
        ax.text(i + width / 2, dr + 0.5, f"{dr:.0f}%",
                ha="center", va="bottom", fontsize=7)

    ax.set_ylim(0, 115)
    ax.set_xlabel("Kernel Configuration", fontsize=11)
    ax.set_ylabel("% of Peak Sustained Throughput", fontsize=11)
    ax.set_title(title, fontsize=12, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=9)
    ax.legend(fontsize=9)
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved throughput comparison: {output_path}")


# ---------------------------------------------------------------------------
# Demo / standalone test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    sys.path.insert(0, "..")
    from lib.gpu_specs import GPU_SPECS

    specs = GPU_SPECS["a100_40gb"]

    plot = RooflinePlot(gpu_specs=specs, dtype="float32",
                        title="CUDA Roofline Model (A100 40GB, FP32)")

    # Theoretical positions for common teaching/example kernels
    plot.add_theoretical("matmul naive (float)", ai=1.0, color=PALETTE[3])
    plot.add_theoretical("matmul tiled bd=16 (float)", ai=16.0, color=PALETTE[0])
    plot.add_theoretical("matmul tiled bd=32 (float)", ai=32.0, color=PALETTE[1])
    plot.add_theoretical("reduce N=2^30", ai=0.25, color=PALETTE[2])

    # Example achieved points (what you might see from ncu)
    plot.add_kernel("matmul n=1024 bd=16 (actual)", ai=14.0, gflops=8200,
                    color=PALETTE[0], marker="s",
                    annotation="n=1024")
    plot.add_kernel("reduce N=2^30 tpb=1024 (actual)", ai=0.24, gflops=None,
                    bw_gbps=280, color=PALETTE[2], marker="^",
                    annotation="N=2^30")

    plot.save("roofline_demo.png")
    print("Demo: saved roofline_demo.png")
