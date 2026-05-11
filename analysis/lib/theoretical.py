"""
Theoretical performance bounds for CUDA kernels.

Computes:
- Arithmetic intensity (FLOP/byte) for common algorithms
- Roofline bounds (memory-bound vs compute-bound ceiling)
- CUDA occupancy from kernel launch parameters
- Expected GFLOPS and bandwidth utilization

All calculations are purely analytical - no GPU required.

Usage:
    from lib.theoretical import matmul_bounds, reduction_bounds, cuda_occupancy
    from lib.gpu_specs import GPU_SPECS, detect_gpu

    gpu_key = detect_gpu() or "a100_40gb"
    specs = GPU_SPECS[gpu_key]

    result = matmul_bounds(n=1024, block_dim=16, dtype="float32", gpu_specs=specs)
    print(result)

Agent note: Run this script standalone to print a reference table of common
CUDA kernel bounds.
"""

import math
from typing import Optional

# ---------------------------------------------------------------------------
# Data type sizes
# ---------------------------------------------------------------------------

DTYPE_BYTES = {
    "int32": 4, "int": 4,
    "float32": 4, "float": 4,
    "float64": 8, "double": 8,
}

DTYPE_LABEL = {
    "int32": "int", "int": "int",
    "float32": "float", "float": "float",
    "float64": "double", "double": "double",
}


# ---------------------------------------------------------------------------
# Arithmetic intensity helpers
# ---------------------------------------------------------------------------

def arithmetic_intensity(flops: float, dram_bytes: float) -> float:
    """
    Arithmetic intensity = FLOP / DRAM byte.

    Higher = more compute-relative-to-bandwidth = more compute-bound.
    """
    if dram_bytes == 0:
        return float("inf")
    return flops / dram_bytes


def roofline_ceiling(ai: float, gpu_specs: dict, dtype: str = "float32") -> float:
    """
    Roofline performance ceiling in GFLOPS for a given arithmetic intensity.

    Returns min(peak_compute, peak_bandwidth * AI).
    """
    bw_gbs = gpu_specs["memory_bandwidth_gbps"]  # GB/s
    if dtype in ("float64", "double"):
        peak_gflops = gpu_specs["peak_fp64_tflops"] * 1000
    elif dtype in ("int32", "int"):
        peak_gflops = gpu_specs["peak_int32_tops"] * 1000
    else:
        peak_gflops = gpu_specs["peak_fp32_tflops"] * 1000

    memory_ceiling_gflops = bw_gbs * ai  # GB/s * FLOP/byte = GFLOPS
    return min(peak_gflops, memory_ceiling_gflops)


def bottleneck(ai: float, gpu_specs: dict, dtype: str = "float32") -> str:
    """Return "memory-bound" or "compute-bound" based on ridge point."""
    bw = gpu_specs["memory_bandwidth_gbps"] * 1e9
    if dtype in ("float64", "double"):
        compute = gpu_specs["peak_fp64_tflops"] * 1e12
    elif dtype in ("int32", "int"):
        compute = gpu_specs["peak_int32_tops"] * 1e12
    else:
        compute = gpu_specs["peak_fp32_tflops"] * 1e12
    ridge = compute / bw
    return "compute-bound" if ai > ridge else "memory-bound"


# ---------------------------------------------------------------------------
# Tiled matrix multiplication
# ---------------------------------------------------------------------------

def matmul_bounds(n: int, block_dim: int, dtype: str, gpu_specs: dict) -> dict:
    """
    Theoretical performance bounds for tiled matrix multiplication C = A*B.

    Tiling reduces DRAM traffic by factor block_dim compared to naive.
    Each element of A and B is fetched from DRAM once per output row/col tile,
    then reused block_dim times from shared memory.

    Args:
        n:          Matrix dimension (n×n)
        block_dim:  Thread block dimension (block_dim × block_dim threads/block)
        dtype:      "float32", "float64", or "int32"
        gpu_specs:  Dict from gpu_specs.GPU_SPECS

    Returns dict with:
        flops:              Total floating-point operations
        dram_bytes_naive:   DRAM bytes if no tiling (all loads from global mem)
        dram_bytes_tiled:   DRAM bytes with tiling (shared mem reuse)
        ai_naive:           Arithmetic intensity without tiling
        ai_tiled:           Arithmetic intensity with tiling
        peak_gflops:        GPU peak (dtype-appropriate)
        roofline_naive:     Performance ceiling (naive) in GFLOPS
        roofline_tiled:     Performance ceiling (tiled) in GFLOPS
        bottleneck_naive:   "memory-bound" or "compute-bound"
        bottleneck_tiled:   "memory-bound" or "compute-bound"
        occ:                Theoretical occupancy dict (see cuda_occupancy())
        shared_mem_bytes:   Shared memory per block (2 tiles)
    """
    nbytes = DTYPE_BYTES[dtype]

    # FLOPs: each output element requires n multiply-adds = 2n FLOP
    # Total: n^2 output elements × 2n FLOP = 2n^3
    flops = 2.0 * n ** 3

    # DRAM bytes - naive (no caching):
    #   Each output C[i,j] reads entire row i of A and column j of B
    #   = n^2 * 2n * nbytes = 2 * n^3 * nbytes
    #   Plus n^2 * nbytes to write C
    dram_bytes_naive = (2 * n ** 3 + n ** 2) * nbytes

    # DRAM bytes - tiled:
    #   With shared-memory tiling, each A[i][k] is accessed by all n/block_dim
    #   output column blocks that include row i → loaded n/block_dim times total.
    #   Total A reads = n^2 × (n/block_dim) × nbytes = n^3/block_dim × nbytes
    #   Same for B. Plus n^2 × nbytes to write C.
    #
    #   This gives AI_tiled = 2n^3 / (2n^3/block_dim × nbytes) = block_dim/nbytes.
    #   For float32: AI = block_dim/4 (e.g., 4.0 for bd=16, 8.0 for bd=32).
    #   This is INDEPENDENT of n.
    #
    #   Key insight: on A100 (ridge ≈ 12.5 FLOP/byte), block_dim/4 ≤ 8 means
    #   tiled matmul is still MEMORY-BOUND. The benefit is block_dim× reduction
    #   in DRAM traffic vs naive, not compute-bound behavior.
    dram_bytes_tiled = (2 * n ** 3 / block_dim + n ** 2) * nbytes

    ai_naive = arithmetic_intensity(flops, dram_bytes_naive)
    ai_tiled = arithmetic_intensity(flops, dram_bytes_tiled)

    if dtype in ("float64", "double"):
        peak_gflops = gpu_specs["peak_fp64_tflops"] * 1000
    elif dtype in ("int32", "int"):
        peak_gflops = gpu_specs["peak_int32_tops"] * 1000
    else:
        peak_gflops = gpu_specs["peak_fp32_tflops"] * 1000

    roof_naive = roofline_ceiling(ai_naive, gpu_specs, dtype)
    roof_tiled = roofline_ceiling(ai_tiled, gpu_specs, dtype)

    shared_mem_bytes = 2 * block_dim * block_dim * nbytes

    occ = cuda_occupancy(
        threads_per_block=block_dim * block_dim,
        shared_mem_per_block_bytes=shared_mem_bytes,
        gpu_specs=gpu_specs,
    )

    return {
        "kernel": f"matmul_tiled (n={n}, block_dim={block_dim}, dtype={DTYPE_LABEL[dtype]})",
        "n": n,
        "block_dim": block_dim,
        "dtype": DTYPE_LABEL[dtype],
        "flops": flops,
        "dram_bytes_naive": dram_bytes_naive,
        "dram_bytes_tiled": dram_bytes_tiled,
        "ai_naive": ai_naive,
        "ai_tiled": ai_tiled,
        "peak_gflops": peak_gflops,
        "roofline_naive_gflops": roof_naive,
        "roofline_tiled_gflops": roof_tiled,
        "bottleneck_naive": bottleneck(ai_naive, gpu_specs, dtype),
        "bottleneck_tiled": bottleneck(ai_tiled, gpu_specs, dtype),
        "shared_mem_bytes": shared_mem_bytes,
        "occupancy": occ,
        # Derived: speedup tiling can provide over naive (same bottleneck comparison)
        "tiling_speedup_vs_naive": roof_tiled / roof_naive if roof_naive > 0 else float("inf"),
    }


# ---------------------------------------------------------------------------
# Parallel reduction
# ---------------------------------------------------------------------------

def reduction_bounds(n: int, threads_per_block: int, gpu_specs: dict) -> dict:
    """
    Theoretical performance bounds for parallel reduction (sum).

    Uses Reduction #4 algorithm: "First Add During Load."
    Each thread loads 2 elements → num_blocks = ceil(n / (2 * tpb))
    Multi-pass: repeated until 1 block remains.

    Args:
        n:                 Number of elements to reduce
        threads_per_block: Threads per CUDA block
        gpu_specs:         Dict from gpu_specs.GPU_SPECS

    Returns dict with key metrics.
    """
    nbytes = 4  # float32

    # ─── FLOP count ───────────────────────────────────────────────────────
    # Each pass does n_in - 1 additions (approximately n_in for large n).
    # Multi-pass total ≈ n + n/2 + n/4 + ... ≈ 2n (geometric series)
    flops = 2.0 * n  # approximate total additions

    # ─── DRAM bytes ───────────────────────────────────────────────────────
    # Pass 1: read n floats = n * 4 bytes
    # Pass 2: read num_blocks1 floats, etc.
    # Total DRAM reads ≈ n * 4 * (1 + 1/threads_per_block + ...) ≈ n * 4 * 2
    # But for practical purposes: dominant term is first pass = n * nbytes
    num_passes = _count_reduction_passes(n, threads_per_block)
    dram_reads_bytes = 0
    cur_n = n
    for _ in range(num_passes):
        dram_reads_bytes += cur_n * nbytes
        cur_n = math.ceil(cur_n / (2 * threads_per_block))
    # Write bytes: (num_blocks per pass) floats per pass, minor vs reads
    dram_bytes = dram_reads_bytes  # dominated by reads

    ai = arithmetic_intensity(flops, dram_bytes)
    peak_gflops = gpu_specs["peak_fp32_tflops"] * 1000
    roof = roofline_ceiling(ai, gpu_specs, "float32")

    # Ideal bandwidth utilization: doing n float reads in one pass
    peak_bw = gpu_specs["memory_bandwidth_gbps"] * 1e9  # bytes/s
    # Minimum possible time (if we perfectly saturate bandwidth):
    min_time_ms = (n * nbytes / peak_bw) * 1e3

    occ = cuda_occupancy(
        threads_per_block=threads_per_block,
        shared_mem_per_block_bytes=threads_per_block * nbytes,
        gpu_specs=gpu_specs,
    )

    return {
        "kernel": f"reduction_sum (n={n}, tpb={threads_per_block})",
        "n": n,
        "threads_per_block": threads_per_block,
        "dtype": "float",
        "flops": flops,
        "dram_bytes": dram_bytes,
        "num_passes": num_passes,
        "ai": ai,
        "peak_gflops": peak_gflops,
        "roofline_gflops": roof,
        "bottleneck": bottleneck(ai, gpu_specs, "float32"),
        "peak_bandwidth_gbps": gpu_specs["memory_bandwidth_gbps"],
        "ideal_min_time_ms": min_time_ms,
        "occupancy": occ,
    }


def _count_reduction_passes(n: int, threads_per_block: int) -> int:
    """Count how many kernel launches the multi-pass reduce() needs."""
    passes = 0
    cur_n = n
    while cur_n > 1:
        cur_n = math.ceil(cur_n / (2 * threads_per_block))
        passes += 1
    return passes


# ---------------------------------------------------------------------------
# CUDA occupancy calculator
# ---------------------------------------------------------------------------

def cuda_occupancy(
    threads_per_block: int,
    shared_mem_per_block_bytes: int,
    gpu_specs: dict,
    registers_per_thread: int = 32,  # typical for simple kernels; use ptxas output for accuracy
) -> dict:
    """
    Compute theoretical CUDA occupancy given kernel launch parameters.

    Occupancy = active_warps_per_SM / max_warps_per_SM

    The limiting factor is the minimum of:
    1. Thread limit: floor(max_threads_per_SM / threads_per_block) * threads_per_block
    2. Block limit: max_blocks_per_SM
    3. Shared memory limit: floor(max_shm_per_SM / shm_per_block)
    4. Register limit: floor(max_regs_per_SM / (regs_per_thread * threads_per_block))

    Args:
        threads_per_block:          Threads in each block
        shared_mem_per_block_bytes: Bytes of shared memory per block
        gpu_specs:                  Dict from GPU_SPECS
        registers_per_thread:       Registers used per thread (ptxas -v output)

    Returns dict with:
        occupancy_pct:      Theoretical occupancy (0-100)
        active_warps_per_sm: Active warps per SM
        max_warps_per_sm:    GPU max
        limiting_factor:     Which resource limits occupancy
        blocks_per_sm:       How many blocks fit per SM
    """
    max_threads_sm = gpu_specs["max_threads_per_sm"]
    max_blocks_sm = gpu_specs["max_blocks_per_sm"]
    max_warps_sm = gpu_specs["max_warps_per_sm"]
    max_regs_sm = gpu_specs["max_registers_per_sm"]
    max_shm_sm_bytes = gpu_specs["max_shared_mem_per_sm_kb"] * 1024
    warp_size = gpu_specs.get("warp_size", 32)

    warps_per_block = math.ceil(threads_per_block / warp_size)

    # ─── Limit 1: Thread limit ────────────────────────────────────────────
    blocks_by_threads = max_threads_sm // threads_per_block if threads_per_block > 0 else 0
    blocks_by_threads = min(blocks_by_threads, max_blocks_sm)

    # ─── Limit 2: Block limit ─────────────────────────────────────────────
    blocks_by_block_limit = max_blocks_sm

    # ─── Limit 3: Shared memory limit ────────────────────────────────────
    if shared_mem_per_block_bytes > 0:
        blocks_by_shm = max_shm_sm_bytes // shared_mem_per_block_bytes
    else:
        blocks_by_shm = max_blocks_sm  # no constraint

    # ─── Limit 4: Register limit ──────────────────────────────────────────
    regs_per_block = registers_per_thread * threads_per_block
    # Registers are allocated in units of 256 per warp on most architectures
    regs_per_warp = registers_per_thread * warp_size
    regs_per_warp_aligned = math.ceil(regs_per_warp / 256) * 256
    regs_per_block_aligned = regs_per_warp_aligned * warps_per_block
    if regs_per_block_aligned > 0:
        blocks_by_regs = max_regs_sm // regs_per_block_aligned
    else:
        blocks_by_regs = max_blocks_sm

    # ─── Final: minimum determines actual blocks per SM ───────────────────
    limits = {
        "threads": blocks_by_threads,
        "block_limit": blocks_by_block_limit,
        "shared_memory": min(blocks_by_shm, max_blocks_sm),
        "registers": min(blocks_by_regs, max_blocks_sm),
    }
    actual_blocks_sm = min(limits.values())
    limiting_factor = min(limits, key=limits.get)

    active_warps = actual_blocks_sm * warps_per_block
    occupancy_pct = (active_warps / max_warps_sm) * 100.0

    return {
        "occupancy_pct": round(min(occupancy_pct, 100.0), 1),
        "active_warps_per_sm": active_warps,
        "max_warps_per_sm": max_warps_sm,
        "blocks_per_sm": actual_blocks_sm,
        "limiting_factor": limiting_factor,
        "limit_breakdown": {k: v for k, v in limits.items()},
    }


# ---------------------------------------------------------------------------
# Memory bandwidth analysis
# ---------------------------------------------------------------------------

def bandwidth_efficiency(
    achieved_time_ms: float,
    n_bytes: int,
    gpu_specs: dict,
) -> dict:
    """
    Compute memory bandwidth efficiency from timing data.

    Args:
        achieved_time_ms: Measured kernel time in milliseconds
        n_bytes:          Bytes transferred (reads + writes)
        gpu_specs:        GPU spec dict

    Returns dict with achieved_gbps, efficiency_pct.
    """
    time_s = achieved_time_ms / 1000.0
    achieved_gbps = (n_bytes / 1e9) / time_s
    peak_gbps = gpu_specs["memory_bandwidth_gbps"]
    efficiency_pct = (achieved_gbps / peak_gbps) * 100.0
    return {
        "achieved_gbps": achieved_gbps,
        "peak_gbps": peak_gbps,
        "efficiency_pct": efficiency_pct,
    }


# ---------------------------------------------------------------------------
# Standalone reference table
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    sys.path.insert(0, "..")
    from lib.gpu_specs import GPU_SPECS, detect_gpu, ridge_point

    gpu_key = detect_gpu() or "a100_40gb"
    specs = GPU_SPECS[gpu_key]
    print(f"GPU: {specs['full_name']}")
    print(f"  Peak FP32:  {specs['peak_fp32_tflops']} TFLOPS")
    print(f"  Peak FP64:  {specs['peak_fp64_tflops']} TFLOPS")
    print(f"  Bandwidth:  {specs['memory_bandwidth_gbps']} GB/s")
    print(f"  Ridge (fp32): {ridge_point(gpu_key, 'float32'):.2f} FLOP/byte")
    print(f"  Ridge (fp64): {ridge_point(gpu_key, 'float64'):.2f} FLOP/byte")
    print()

    # ─── Matrix multiplication ────────────────────────────────────────────
    print("=" * 70)
    print("TILED MATRIX MULTIPLICATION - THEORETICAL BOUNDS")
    print("=" * 70)
    configs = [
        (256, 16, "float32"), (256, 32, "float32"),
        (1024, 16, "float32"), (1024, 32, "float32"),
        (4096, 16, "float32"), (4096, 32, "float32"),
        (16384, 16, "float32"), (16384, 32, "float32"),
        (1024, 16, "float64"), (1024, 32, "float64"),
    ]
    header = f"{'n':>6}  {'bd':>4}  {'dtype':>7}  {'AI_tiled':>10}  {'Roof_tiled':>12}  {'Occ%':>6}  {'Bottleneck'}"
    print(header)
    print("-" * len(header))
    for n, bd, dt in configs:
        b = matmul_bounds(n, bd, dt, specs)
        print(f"{n:>6}  {bd:>4}  {dt:>7}  "
              f"{b['ai_tiled']:>10.2f}  "
              f"{b['roofline_tiled_gflops']:>10.1f} G  "
              f"{b['occupancy']['occupancy_pct']:>5.1f}%  "
              f"{b['bottleneck_tiled']}")

    print()
    print("=" * 70)
    print("PARALLEL REDUCTION - THEORETICAL BOUNDS")
    print("=" * 70)
    reduce_configs = [
        (2**20, 256), (2**20, 1024),
        (2**25, 256), (2**25, 1024),
        (2**30, 256), (2**30, 1024),
    ]
    header2 = f"{'N':>12}  {'tpb':>6}  {'AI':>8}  {'Passes':>6}  {'Occ%':>6}  {'minTime_ms':>10}"
    print(header2)
    print("-" * len(header2))
    for n, tpb in reduce_configs:
        b = reduction_bounds(n, tpb, specs)
        print(f"{n:>12}  {tpb:>6}  {b['ai']:>8.4f}  "
              f"{b['num_passes']:>6}  "
              f"{b['occupancy']['occupancy_pct']:>5.1f}%  "
              f"{b['ideal_min_time_ms']:>10.3f}")
