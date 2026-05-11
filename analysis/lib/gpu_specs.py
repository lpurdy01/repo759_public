"""
GPU hardware specifications database and runtime detection.

Covers GPUs commonly found in university HPC clusters running CUDA workloads.
Specs sourced from NVIDIA product pages and whitepapers.

Usage:
    gpu = detect_gpu()          # auto-detect via nvidia-smi
    specs = GPU_SPECS[gpu]      # lookup dict
    bw = specs["memory_bandwidth_gbps"]

Agent note: Call detect_gpu() at the start of any analysis to ensure theoretical
bounds use the correct hardware limits. The returned name is a key in GPU_SPECS.
"""

import subprocess
import re
from typing import Optional

# ---------------------------------------------------------------------------
# Hardware database
# Keys are normalized model name strings (lowercase, spaces → underscores).
# ---------------------------------------------------------------------------

GPU_SPECS = {
    # ─── NVIDIA A100 ──────────────────────────────────────────────────────
    "a100_80gb": {
        "full_name": "NVIDIA A100 80GB SXM",
        "architecture": "Ampere",  # sm_80
        "sm_version": 80,
        "sm_count": 108,
        # Peak throughput
        "peak_fp32_tflops": 19.5,
        "peak_fp64_tflops": 9.7,
        "peak_fp16_tflops": 77.6,
        "peak_int32_tops": 19.5,
        # Memory
        "memory_bandwidth_gbps": 2039.0,
        "memory_type": "HBM2e",
        "vram_gb": 80,
        "l2_cache_mb": 40.0,
        # Per-SM limits
        "max_threads_per_sm": 2048,
        "max_blocks_per_sm": 32,
        "max_warps_per_sm": 64,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 164,  # configurable up to 164KB
        "max_shared_mem_per_block_kb": 48,  # default; can be raised to 99KB
        "warp_size": 32,
    },
    "a100_40gb": {
        "full_name": "NVIDIA A100 40GB PCIe",
        "architecture": "Ampere",
        "sm_version": 80,
        "sm_count": 108,
        "peak_fp32_tflops": 19.5,
        "peak_fp64_tflops": 9.7,
        "peak_fp16_tflops": 77.6,
        "peak_int32_tops": 19.5,
        "memory_bandwidth_gbps": 1555.0,
        "memory_type": "HBM2",
        "vram_gb": 40,
        "l2_cache_mb": 40.0,
        "max_threads_per_sm": 2048,
        "max_blocks_per_sm": 32,
        "max_warps_per_sm": 64,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 164,
        "max_shared_mem_per_block_kb": 48,
        "warp_size": 32,
    },
    # ─── NVIDIA V100 ──────────────────────────────────────────────────────
    "v100_32gb": {
        "full_name": "NVIDIA Tesla V100 32GB SXM2",
        "architecture": "Volta",
        "sm_version": 70,
        "sm_count": 80,
        "peak_fp32_tflops": 15.7,
        "peak_fp64_tflops": 7.8,
        "peak_fp16_tflops": 31.4,
        "peak_int32_tops": 15.7,
        "memory_bandwidth_gbps": 900.0,
        "memory_type": "HBM2",
        "vram_gb": 32,
        "l2_cache_mb": 6.0,
        "max_threads_per_sm": 2048,
        "max_blocks_per_sm": 32,
        "max_warps_per_sm": 64,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 96,
        "max_shared_mem_per_block_kb": 48,
        "warp_size": 32,
    },
    "v100_16gb": {
        "full_name": "NVIDIA Tesla V100 16GB PCIe",
        "architecture": "Volta",
        "sm_version": 70,
        "sm_count": 80,
        "peak_fp32_tflops": 14.0,
        "peak_fp64_tflops": 7.0,
        "peak_fp16_tflops": 28.0,
        "peak_int32_tops": 14.0,
        "memory_bandwidth_gbps": 900.0,
        "memory_type": "HBM2",
        "vram_gb": 16,
        "l2_cache_mb": 6.0,
        "max_threads_per_sm": 2048,
        "max_blocks_per_sm": 32,
        "max_warps_per_sm": 64,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 96,
        "max_shared_mem_per_block_kb": 48,
        "warp_size": 32,
    },
    # ─── NVIDIA T4 ────────────────────────────────────────────────────────
    "t4": {
        "full_name": "NVIDIA Tesla T4",
        "architecture": "Turing",
        "sm_version": 75,
        "sm_count": 40,
        "peak_fp32_tflops": 8.1,
        "peak_fp64_tflops": 0.255,
        "peak_fp16_tflops": 65.1,
        "peak_int32_tops": 8.1,
        "memory_bandwidth_gbps": 320.0,
        "memory_type": "GDDR6",
        "vram_gb": 16,
        "l2_cache_mb": 4.0,
        "max_threads_per_sm": 1024,
        "max_blocks_per_sm": 16,
        "max_warps_per_sm": 32,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 64,
        "max_shared_mem_per_block_kb": 48,
        "warp_size": 32,
    },
    # ─── NVIDIA RTX 3090 ──────────────────────────────────────────────────
    "rtx_3090": {
        "full_name": "NVIDIA GeForce RTX 3090",
        "architecture": "Ampere",
        "sm_version": 86,
        "sm_count": 82,
        "peak_fp32_tflops": 35.6,
        "peak_fp64_tflops": 0.556,
        "peak_fp16_tflops": 71.0,
        "peak_int32_tops": 35.6,
        "memory_bandwidth_gbps": 936.2,
        "memory_type": "GDDR6X",
        "vram_gb": 24,
        "l2_cache_mb": 6.0,
        "max_threads_per_sm": 1536,
        "max_blocks_per_sm": 16,
        "max_warps_per_sm": 48,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 100,
        "max_shared_mem_per_block_kb": 48,
        "warp_size": 32,
    },
    # ─── NVIDIA RTX A5000 (common workstation/server) ─────────────────────
    "rtx_a5000": {
        "full_name": "NVIDIA RTX A5000",
        "architecture": "Ampere",
        "sm_version": 86,
        "sm_count": 64,
        "peak_fp32_tflops": 27.8,
        "peak_fp64_tflops": 0.434,
        "peak_fp16_tflops": 55.6,
        "peak_int32_tops": 27.8,
        "memory_bandwidth_gbps": 768.0,
        "memory_type": "GDDR6",
        "vram_gb": 24,
        "l2_cache_mb": 6.0,
        "max_threads_per_sm": 1536,
        "max_blocks_per_sm": 16,
        "max_warps_per_sm": 48,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 100,
        "max_shared_mem_per_block_kb": 48,
        "warp_size": 32,
    },
    # ─── NVIDIA RTX 2080 Ti ───────────────────────────────────────────────
    "rtx_2080_ti": {
        "full_name": "NVIDIA GeForce RTX 2080 Ti",
        "architecture": "Turing",
        "sm_version": 75,
        "sm_count": 68,
        "peak_fp32_tflops": 13.4,
        "peak_fp64_tflops": 0.420,
        "peak_fp16_tflops": 26.9,
        "peak_int32_tops": 13.4,
        "memory_bandwidth_gbps": 616.0,
        "memory_type": "GDDR6",
        "vram_gb": 11,
        "l2_cache_mb": 5.5,
        "max_threads_per_sm": 1024,
        "max_blocks_per_sm": 16,
        "max_warps_per_sm": 32,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 64,
        "max_shared_mem_per_block_kb": 48,
        "warp_size": 32,
    },
    # ─── NVIDIA H100 ──────────────────────────────────────────────────────
    "h100_sxm": {
        "full_name": "NVIDIA H100 SXM5",
        "architecture": "Hopper",
        "sm_version": 90,
        "sm_count": 132,
        "peak_fp32_tflops": 67.0,
        "peak_fp64_tflops": 33.5,
        "peak_fp16_tflops": 267.6,
        "peak_int32_tops": 67.0,
        "memory_bandwidth_gbps": 3350.0,
        "memory_type": "HBM3",
        "vram_gb": 80,
        "l2_cache_mb": 50.0,
        "max_threads_per_sm": 2048,
        "max_blocks_per_sm": 32,
        "max_warps_per_sm": 64,
        "max_registers_per_sm": 65536,
        "max_shared_mem_per_sm_kb": 228,
        "max_shared_mem_per_block_kb": 48,
        "warp_size": 32,
    },
}

# ---------------------------------------------------------------------------
# nvidia-smi name → GPU_SPECS key mapping
# Add entries here as new GPUs appear on Euler.
# ---------------------------------------------------------------------------

_SMINAME_TO_KEY = {
    # Substrings of nvidia-smi output → GPS_SPECS key
    "A100-SXM4-80GB": "a100_80gb",
    "A100-SXM4-40GB": "a100_40gb",
    "A100-PCIE-40GB": "a100_40gb",
    "A100": "a100_40gb",          # generic fallback
    "V100-SXM2-32GB": "v100_32gb",
    "V100-PCIE-32GB": "v100_32gb",
    "V100-PCIE-16GB": "v100_16gb",
    "V100": "v100_32gb",          # generic fallback
    "Tesla T4": "t4",
    "T4": "t4",
    "RTX 3090": "rtx_3090",
    "RTX A5000": "rtx_a5000",
    "RTX 2080 Ti": "rtx_2080_ti",
    "H100 SXM": "h100_sxm",
    "H100": "h100_sxm",
}


def detect_gpu() -> Optional[str]:
    """
    Query nvidia-smi to detect the current GPU model.

    Returns the GPU_SPECS key (e.g. "a100_80gb") or None if detection fails.
    Agents should fall back to prompting the user for the GPU name if None.
    """
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode != 0:
            return None
        gpu_name = result.stdout.strip().splitlines()[0].strip()
        return _normalize_gpu_name(gpu_name)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def _normalize_gpu_name(smi_name: str) -> Optional[str]:
    """Map an nvidia-smi GPU name string to a GPU_SPECS key."""
    for pattern, key in _SMINAME_TO_KEY.items():
        if pattern in smi_name:
            return key
    # Last resort: try lowercasing and stripping
    lower = smi_name.lower().replace(" ", "_").replace("-", "_")
    if lower in GPU_SPECS:
        return lower
    return None


def get_specs(gpu_key: Optional[str]) -> dict:
    """
    Return the spec dict for gpu_key, or a generic fallback for unknown GPUs.

    The fallback uses A100 40GB specs as a reasonable HPC default.
    """
    if gpu_key and gpu_key in GPU_SPECS:
        return GPU_SPECS[gpu_key]
    # Return a clearly-labeled unknown entry
    fallback = dict(GPU_SPECS["a100_40gb"])
    fallback["full_name"] = f"UNKNOWN (using A100 40GB as fallback)"
    return fallback


def ridge_point(gpu_key: str, dtype: str = "float32") -> float:
    """
    Roofline ridge point: arithmetic intensity (FLOP/byte) where compute
    and memory ceilings intersect.

    ridge = peak_compute / peak_bandwidth

    dtype: "float32", "float64", "int32"
    """
    specs = get_specs(gpu_key)
    bw = specs["memory_bandwidth_gbps"] * 1e9  # bytes/s
    if dtype in ("float32", "float"):
        compute = specs["peak_fp32_tflops"] * 1e12  # FLOPS
    elif dtype in ("float64", "double"):
        compute = specs["peak_fp64_tflops"] * 1e12
    elif dtype in ("int32", "int"):
        compute = specs["peak_int32_tops"] * 1e12
    else:
        compute = specs["peak_fp32_tflops"] * 1e12
    return compute / bw  # FLOP/byte


if __name__ == "__main__":
    gpu = detect_gpu()
    if gpu:
        specs = get_specs(gpu)
        print(f"Detected GPU: {specs['full_name']}")
        print(f"  Peak FP32:        {specs['peak_fp32_tflops']:.1f} TFLOPS")
        print(f"  Memory bandwidth: {specs['memory_bandwidth_gbps']:.0f} GB/s")
        print(f"  Ridge point (fp32): {ridge_point(gpu, 'float32'):.2f} FLOP/byte")
        print(f"  Ridge point (fp64): {ridge_point(gpu, 'float64'):.2f} FLOP/byte")
    else:
        print("Could not detect GPU. Is nvidia-smi available?")
        print("Available GPUs in database:", ", ".join(GPU_SPECS.keys()))
