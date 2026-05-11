"""
Parser for Nsight Compute (ncu) profiling output.

Supports:
  - ncu --csv output (primary format for agentic use)
  - ncu plain text summary output (fallback parsing)

ncu produces detailed per-kernel hardware counter metrics.
This module normalizes the output into a clean Python dict/DataFrame.

Recommended ncu invocation (see hw05/profile.sh for full SLURM context):

    ncu --csv \\
        --metrics {METRIC_SET} \\
        --print-summary per-kernel \\
        ./task1 1024 16 > ncu_task1.csv

    ncu --export ncu_task1.ncu-rep ./task1 1024 16

The .ncu-rep file can be opened in Nsight Compute UI for interactive analysis.
The CSV output is parsed here for agentic/automated analysis.

Agent note:
  Call parse_ncu_csv(path) → returns list of KernelProfile dicts.
  Each dict has normalized metric names that work across GPU architectures.
"""

import csv
import io
import json
import os
import re
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# Metric name sets for ncu --metrics argument
# ---------------------------------------------------------------------------

# Core "Speed of Light" metrics - available on Volta, Turing, Ampere, Hopper
SOL_METRICS = [
    "sm__throughput.avg.pct_of_peak_sustained_elapsed",
    "gpu__dram_throughput.avg.pct_of_peak_sustained_elapsed",
    "sm__warps_active.avg.pct_of_peak_sustained_elapsed",
    "l1tex__throughput.avg.pct_of_peak_sustained_elapsed",
    "lts__throughput.avg.pct_of_peak_sustained_elapsed",
]

# FLOP counters (Volta/Turing/Ampere/Hopper)
FLOP_METRICS = [
    "smsp__sass_thread_inst_executed_op_ffma_pred_on.sum",   # FP32 FMA
    "smsp__sass_thread_inst_executed_op_fadd_pred_on.sum",   # FP32 add
    "smsp__sass_thread_inst_executed_op_fmul_pred_on.sum",   # FP32 mul
    "smsp__sass_thread_inst_executed_op_dfma_pred_on.sum",   # FP64 FMA
    "smsp__sass_thread_inst_executed_op_dadd_pred_on.sum",   # FP64 add
    "smsp__sass_thread_inst_executed_op_dmul_pred_on.sum",   # FP64 mul
    "smsp__sass_thread_inst_executed_op_imad_pred_on.sum",   # INT multiply-add
    "smsp__sass_thread_inst_executed_op_iadd_pred_on.sum",   # INT add
]

# Memory transfer counters (DRAM level)
MEMORY_METRICS = [
    "dram__bytes_read.sum",
    "dram__bytes_write.sum",
    "l1tex__t_bytes_pipe_lsu_mem_global_op_ld.sum",   # L1 global loads
    "l1tex__t_bytes_pipe_lsu_mem_global_op_st.sum",   # L1 global stores
    "lts__t_bytes.sum",                                # L2 total bytes
]

# Timing
TIMING_METRICS = [
    "gpu__time_duration.sum",   # kernel duration in ns
]

# Occupancy (from ncu)
OCCUPANCY_METRICS = [
    "sm__warps_active.avg.pct_of_peak_sustained_elapsed",
    "smsp__maximum_warps_avg_per_active_cycle",
]

# Full metric set for comprehensive profiling
ALL_METRICS = SOL_METRICS + FLOP_METRICS + MEMORY_METRICS + TIMING_METRICS

# Comma-joined string for --metrics argument
METRIC_STRING = ",".join(ALL_METRICS)


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------

@dataclass
class KernelProfile:
    """
    Normalized performance metrics for one CUDA kernel invocation.

    Values are set to None if the metric was not collected.
    """
    # Identification
    kernel_name: str = ""
    kernel_shortname: str = ""  # stripped template params for readability
    invocation_id: int = 0      # which invocation (ncu profiles all launches)

    # Speed of Light (% of peak)
    sm_throughput_pct: Optional[float] = None      # compute throughput
    dram_throughput_pct: Optional[float] = None    # memory bandwidth
    warp_occupancy_pct: Optional[float] = None     # active warps / max warps
    l1_throughput_pct: Optional[float] = None
    l2_throughput_pct: Optional[float] = None

    # Timing
    duration_ns: Optional[float] = None
    duration_ms: Optional[float] = None

    # Memory (bytes)
    dram_read_bytes: Optional[float] = None
    dram_write_bytes: Optional[float] = None
    l1_global_load_bytes: Optional[float] = None
    l1_global_store_bytes: Optional[float] = None
    l2_bytes: Optional[float] = None

    # Compute (operations count)
    fp32_fma_ops: Optional[float] = None
    fp32_add_ops: Optional[float] = None
    fp32_mul_ops: Optional[float] = None
    fp64_fma_ops: Optional[float] = None
    fp64_add_ops: Optional[float] = None
    fp64_mul_ops: Optional[float] = None
    int_mad_ops: Optional[float] = None

    # Derived (computed by derive_metrics())
    dram_total_bytes: Optional[float] = None
    fp32_flops: Optional[float] = None     # FMAs count as 2 FLOPS
    fp64_flops: Optional[float] = None
    achieved_dram_gbps: Optional[float] = None
    achieved_gflops_fp32: Optional[float] = None
    arithmetic_intensity_fp32: Optional[float] = None   # FLOP/byte

    # Raw dict for any metrics not in above fields
    raw: Dict[str, float] = field(default_factory=dict)

    def derive_metrics(self):
        """Compute derived metrics from raw counters."""
        # Total DRAM bytes
        r = self.dram_read_bytes or 0
        w = self.dram_write_bytes or 0
        if r or w:
            self.dram_total_bytes = r + w

        # FP32 FLOPS: each FMA = 2 ops (multiply + add), each standalone = 1
        fma = self.fp32_fma_ops or 0
        fadd = self.fp32_add_ops or 0
        fmul = self.fp32_mul_ops or 0
        if fma or fadd or fmul:
            self.fp32_flops = 2 * fma + fadd + fmul

        # FP64 FLOPS
        dfma = self.fp64_fma_ops or 0
        dadd = self.fp64_add_ops or 0
        dmul = self.fp64_mul_ops or 0
        if dfma or dadd or dmul:
            self.fp64_flops = 2 * dfma + dadd + dmul

        # Achieved DRAM bandwidth
        if self.dram_total_bytes and self.duration_ns:
            duration_s = self.duration_ns * 1e-9
            self.achieved_dram_gbps = (self.dram_total_bytes / 1e9) / duration_s

        # Achieved GFLOPS (FP32)
        if self.fp32_flops and self.duration_ns:
            duration_s = self.duration_ns * 1e-9
            self.achieved_gflops_fp32 = (self.fp32_flops / 1e9) / duration_s

        # Arithmetic intensity (FP32 FLOPS / DRAM bytes)
        if self.fp32_flops and self.dram_total_bytes and self.dram_total_bytes > 0:
            self.arithmetic_intensity_fp32 = self.fp32_flops / self.dram_total_bytes

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("raw", None)
        return d


# ---------------------------------------------------------------------------
# Metric name → KernelProfile field mapping
# ---------------------------------------------------------------------------

_METRIC_MAP = {
    "sm__throughput.avg.pct_of_peak_sustained_elapsed": "sm_throughput_pct",
    "gpu__dram_throughput.avg.pct_of_peak_sustained_elapsed": "dram_throughput_pct",
    "sm__warps_active.avg.pct_of_peak_sustained_elapsed": "warp_occupancy_pct",
    "l1tex__throughput.avg.pct_of_peak_sustained_elapsed": "l1_throughput_pct",
    "lts__throughput.avg.pct_of_peak_sustained_elapsed": "l2_throughput_pct",
    "gpu__time_duration.sum": "duration_ns",
    "dram__bytes_read.sum": "dram_read_bytes",
    "dram__bytes_write.sum": "dram_write_bytes",
    "l1tex__t_bytes_pipe_lsu_mem_global_op_ld.sum": "l1_global_load_bytes",
    "l1tex__t_bytes_pipe_lsu_mem_global_op_st.sum": "l1_global_store_bytes",
    "lts__t_bytes.sum": "l2_bytes",
    "smsp__sass_thread_inst_executed_op_ffma_pred_on.sum": "fp32_fma_ops",
    "smsp__sass_thread_inst_executed_op_fadd_pred_on.sum": "fp32_add_ops",
    "smsp__sass_thread_inst_executed_op_fmul_pred_on.sum": "fp32_mul_ops",
    "smsp__sass_thread_inst_executed_op_dfma_pred_on.sum": "fp64_fma_ops",
    "smsp__sass_thread_inst_executed_op_dadd_pred_on.sum": "fp64_add_ops",
    "smsp__sass_thread_inst_executed_op_dmul_pred_on.sum": "fp64_mul_ops",
    "smsp__sass_thread_inst_executed_op_imad_pred_on.sum": "int_mad_ops",
}


# ---------------------------------------------------------------------------
# CSV parser
# ---------------------------------------------------------------------------

def parse_ncu_csv(filepath: str) -> List[KernelProfile]:
    """
    Parse ncu --csv output file into a list of KernelProfile objects.

    ncu CSV format (ncu >= 2022):
    ID, Process ID, Process Name, Host Name, Kernel Name, Kernel Time,
    Context, Stream, Section Name, Metric Name, Metric Unit, Metric Value

    One row per (kernel invocation, metric). This function pivots the data
    so each KernelProfile has all metrics for one kernel invocation.

    Args:
        filepath: Path to ncu CSV output file

    Returns:
        List of KernelProfile, one per kernel invocation.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"ncu CSV not found: {filepath}")

    # Read the file, skip comment/header lines starting with ==
    rows = []
    with open(filepath, "r", newline="", encoding="utf-8", errors="replace") as f:
        content = f.read()

    # ncu sometimes prepends lines with "==" - filter them
    clean_lines = [l for l in content.splitlines() if not l.startswith("==")]
    reader = csv.DictReader(io.StringIO("\n".join(clean_lines)))

    # Build (invocation_id, kernel_name) → {metric: value} pivot
    pivot: Dict[tuple, dict] = {}
    pivot_meta: Dict[tuple, dict] = {}

    for row in reader:
        # Normalize header names (strip quotes, whitespace)
        row = {k.strip().strip('"'): v.strip().strip('"') for k, v in row.items()}

        # Try both old-style and new-style column names
        inv_id = _get_col(row, ["ID", "id"])
        kernel_name = _get_col(row, ["Kernel Name", "kernel_name", "KernelName"])
        metric_name = _get_col(row, ["Metric Name", "metric_name", "MetricName"])
        metric_value = _get_col(row, ["Metric Value", "metric_value", "MetricValue"])

        if not kernel_name or not metric_name:
            continue

        key = (inv_id, kernel_name)
        if key not in pivot:
            pivot[key] = {}
            pivot_meta[key] = row
        pivot[key][metric_name.strip()] = metric_value

    # Convert pivot → KernelProfile list
    profiles = []
    for (inv_id, kernel_name), metrics in pivot.items():
        kp = KernelProfile()
        kp.kernel_name = kernel_name
        kp.kernel_shortname = _shorten_kernel_name(kernel_name)
        kp.invocation_id = _safe_int(inv_id)

        for metric_name, value_str in metrics.items():
            field_name = _METRIC_MAP.get(metric_name)
            value = _parse_metric_value(value_str)
            if field_name and value is not None:
                setattr(kp, field_name, value)
            elif value is not None:
                kp.raw[metric_name] = value

        # Convert duration to ms
        if kp.duration_ns is not None:
            kp.duration_ms = kp.duration_ns / 1e6

        kp.derive_metrics()
        profiles.append(kp)

    profiles.sort(key=lambda k: k.invocation_id)
    return profiles


# ---------------------------------------------------------------------------
# Text summary parser (fallback for non-CSV output)
# ---------------------------------------------------------------------------

def parse_ncu_text(filepath: str) -> List[KernelProfile]:
    """
    Parse ncu plain-text summary output (fallback).

    Looks for blocks like:
      SECTION: Speed Of Light Throughput
        Metric Name         Value
        SM [%]              42.5
        ...

    Less reliable than CSV; prefer parse_ncu_csv when possible.
    """
    profiles = []
    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        content = f.read()

    # Split on kernel separators
    kernel_blocks = re.split(r"(?=Kernel: .+)", content)
    for block in kernel_blocks:
        kp = _parse_text_block(block)
        if kp:
            profiles.append(kp)
    return profiles


def _parse_text_block(block: str) -> Optional[KernelProfile]:
    """Parse a single kernel block from ncu text output."""
    kp = KernelProfile()
    m = re.search(r"Kernel:\s+(.+)", block)
    if not m:
        return None
    kp.kernel_name = m.group(1).strip()
    kp.kernel_shortname = _shorten_kernel_name(kp.kernel_name)

    # Extract SM throughput
    m = re.search(r"SM\s+\[%\]\s+([\d.]+)", block)
    if m:
        kp.sm_throughput_pct = float(m.group(1))

    # Extract memory throughput
    m = re.search(r"Memory\s+\[%\]\s+([\d.]+)", block)
    if m:
        kp.dram_throughput_pct = float(m.group(1))

    # Extract duration (ms or us or ns)
    m = re.search(r"Duration\s+([\d.]+)\s*(ms|us|ns|µs)", block)
    if m:
        val = float(m.group(1))
        unit = m.group(2)
        if unit in ("ms",):
            kp.duration_ms = val
            kp.duration_ns = val * 1e6
        elif unit in ("us", "µs"):
            kp.duration_ms = val / 1000
            kp.duration_ns = val * 1e3
        elif unit == "ns":
            kp.duration_ns = val
            kp.duration_ms = val / 1e6

    kp.derive_metrics()
    return kp


# ---------------------------------------------------------------------------
# Utility functions
# ---------------------------------------------------------------------------

def _get_col(row: dict, candidates: list) -> str:
    for c in candidates:
        if c in row:
            return row[c]
    return ""


def _parse_metric_value(value_str: str) -> Optional[float]:
    """Parse a metric value string, handling units like 'K', 'M', 'G'."""
    if not value_str or value_str in ("", "-", "N/A", "n/a"):
        return None
    value_str = value_str.replace(",", "").strip()
    multipliers = {"K": 1e3, "M": 1e6, "G": 1e9, "T": 1e12}
    for suffix, mult in multipliers.items():
        if value_str.endswith(suffix):
            try:
                return float(value_str[:-1]) * mult
            except ValueError:
                return None
    try:
        return float(value_str)
    except ValueError:
        return None


def _shorten_kernel_name(name: str) -> str:
    """Strip template parameters and namespace prefixes for display."""
    # Remove template angle brackets
    short = re.sub(r"<[^>]+>", "", name)
    # Take last component after ::
    if "::" in short:
        short = short.split("::")[-1]
    # Remove trailing whitespace/parens
    short = re.sub(r"\([^)]*\)", "", short).strip()
    return short or name


def _safe_int(s: str) -> int:
    try:
        return int(s)
    except (ValueError, TypeError):
        return 0


# ---------------------------------------------------------------------------
# Summary helpers
# ---------------------------------------------------------------------------

def profiles_to_json(profiles: List[KernelProfile], filepath: str):
    """Save a list of KernelProfile objects to JSON."""
    data = [p.to_dict() for p in profiles]
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)


def print_summary(profiles: List[KernelProfile]):
    """Print a human-readable summary table."""
    print(f"\n{'Kernel':<35} {'SM%':>6} {'DRAM%':>6} {'Occ%':>6} "
          f"{'AI':>8} {'GFLOPs':>8} {'BW_GB/s':>9} {'ms':>7}")
    print("-" * 90)
    for p in profiles:
        print(
            f"{p.kernel_shortname:<35} "
            f"{p.sm_throughput_pct or 0:>6.1f} "
            f"{p.dram_throughput_pct or 0:>6.1f} "
            f"{p.warp_occupancy_pct or 0:>6.1f} "
            f"{p.arithmetic_intensity_fp32 or 0:>8.2f} "
            f"{p.achieved_gflops_fp32 or 0:>8.1f} "
            f"{p.achieved_dram_gbps or 0:>9.1f} "
            f"{p.duration_ms or 0:>7.3f}"
        )


# ---------------------------------------------------------------------------
# ncu command builder
# ---------------------------------------------------------------------------

def build_ncu_command(
    binary: str,
    args: str,
    output_csv: str,
    metrics: Optional[List[str]] = None,
    num_launches: int = 1,
) -> str:
    """
    Build the ncu command string for profiling a binary.

    Args:
        binary:       Path to the CUDA executable
        args:         Command-line arguments for the binary
        output_csv:   Where to write CSV output
        metrics:      List of metric names (defaults to ALL_METRICS)
        num_launches: How many kernel launches to profile (-1 = all)

    Returns the full shell command as a string.
    """
    metrics = metrics or ALL_METRICS
    metric_str = ",".join(metrics)
    launch_flag = f"--launch-count {num_launches}" if num_launches > 0 else ""

    cmd = (
        f"ncu --csv "
        f"--metrics {metric_str} "
        f"--print-summary per-kernel "
        f"{launch_flag} "
        f"{binary} {args} "
        f"> {output_csv} 2>&1"
    )
    return cmd


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <ncu_output.csv>")
        print()
        print("Example ncu command to generate compatible CSV:")
        print(f"  ncu --csv --metrics {METRIC_STRING} ./task1 1024 16 > ncu_task1.csv")
        sys.exit(1)

    filepath = sys.argv[1]
    profiles = parse_ncu_csv(filepath)
    print(f"Parsed {len(profiles)} kernel invocations from {filepath}")
    print_summary(profiles)
