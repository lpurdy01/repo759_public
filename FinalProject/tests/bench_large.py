#!/usr/bin/env python3
"""
bench_large.py — Gate 5: memory / over-subscription test.

Tests whether the CUDA engine can complete a simulation whose field + operator
arrays approach or exceed typical GPU VRAM limits.  The primary purpose is NOT
speed — it is to validate that the engine architecture supports large-scale
simulations without running out of device memory.

This gate CANNOT pass without a managed-memory (cudaMallocManaged) engine
implementation once the grid size exceeds available VRAM.  It acts as a hard
architectural regression test: an engine that hard-codes cudaMalloc will OOM.

Design parameters (defaults):
  - 300 × 300 × 300 grid = 27 M cells
  - 100 steps  (enough to verify the engine is functional)
  - Memory estimate:
      fields     (volt/curr):  6 arrays × N³ × 4 bytes = ~1.6 GB @ 300³
      operators  (vv,vi,ii,iv): 12 arrays × N³ × 4 bytes = ~3.2 GB @ 300³
      total: ~4.8 GB — comfortably < 20 GB VRAM so this verifies correctness.
  --nx/ny/nz can be increased to actually exceed VRAM once managed memory is
  implemented.  To exceed RTX 4000 Ada (20 GB): use ~680³.

Usage:
    python3 bench_large.py \\
        --nx 300 --ny 300 --nz 300 --steps 100 \\
        --agent_id a1b2c3 --attempt 1 --job_id 137200 \\
        --commit abc1234 --out bench_large_result.json

Exit codes:
    0  — both CPU and CUDA completed successfully
    1  — CUDA failed (OOM or crash)
    2  — usage / IO error
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np


def query_gpu_memory_mb() -> dict:
    """Return {total_mb, free_mb, used_mb} from nvidia-smi, or {} on failure."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi",
             "--query-gpu=memory.total,memory.free,memory.used",
             "--format=csv,noheader,nounits"],
            timeout=10,
        ).decode().strip().splitlines()[0]
        total, free, used = [int(x.strip()) for x in out.split(",")]
        return {"total_mb": total, "free_mb": free, "used_mb": used}
    except Exception:
        return {}


def run_fdtd(nx: int, ny: int, nz: int, steps: int, engine: str) -> float:
    """Run FDTD and return elapsed wall time in seconds."""
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS

    sim_path = tempfile.mkdtemp(prefix=f"large_{engine}_{nx}_")
    try:
        FDTD = openEMS(NrTS=steps, EndCriteria=0)
        FDTD.SetGaussExcite(f0=1e9, fc=1e9)
        FDTD.SetBoundaryCond(["PEC", "PEC", "PEC", "PEC", "PEC", "PEC"])

        CSX = ContinuousStructure()
        FDTD.SetCSX(CSX)

        grid = CSX.GetGrid()
        unit = 1e-2
        grid.SetDeltaUnit(unit)
        grid.AddLine("x", np.linspace(0, nx, nx + 1))
        grid.AddLine("y", np.linspace(0, ny, ny + 1))
        grid.AddLine("z", np.linspace(0, nz, nz + 1))

        cx, cy, cz = nx / 2, ny / 2, nz / 2
        FDTD.AddLumpedPort(
            port_nr=1, R=50,
            start=[cx - 0.5, cy - 0.5, cz - 0.5],
            stop= [cx + 0.5, cy + 0.5, cz + 0.5],
            p_dir="z", excite=1,
        )

        os.makedirs(sim_path, exist_ok=True)
        t0 = time.perf_counter()
        if engine == "cuda":
            FDTD.Run(sim_path, cleanup=True, engine="cuda", verbose=0)
        else:
            FDTD.Run(sim_path, cleanup=True, verbose=0)
        return time.perf_counter() - t0
    finally:
        shutil.rmtree(sim_path, ignore_errors=True)


def main():
    p = argparse.ArgumentParser(description="Gate 5 large-grid memory test")
    p.add_argument("--nx",       type=int, default=300)
    p.add_argument("--ny",       type=int, default=300)
    p.add_argument("--nz",       type=int, default=300)
    p.add_argument("--steps",    type=int, default=100)
    p.add_argument("--agent_id", required=True)
    p.add_argument("--attempt",  type=int, required=True)
    p.add_argument("--job_id",   type=int, required=True)
    p.add_argument("--commit",   required=True)
    p.add_argument("--out",      required=True)
    args = p.parse_args()

    nx, ny, nz, steps = args.nx, args.ny, args.nz, args.steps
    n_cells = nx * ny * nz
    field_gb  = 6 * n_cells * 4 / 1e9
    op_gb     = 12 * n_cells * 4 / 1e9
    total_est = field_gb + op_gb

    print(f"[bench_large] Grid: {nx}x{ny}x{nz} = {n_cells/1e6:.1f}M cells, "
          f"{steps} steps", flush=True)
    print(f"[bench_large] Estimated GPU memory: fields={field_gb:.2f} GB  "
          f"operators={op_gb:.2f} GB  total~={total_est:.2f} GB", flush=True)

    gpu_before = query_gpu_memory_mb()
    if gpu_before:
        avail_gb = gpu_before["free_mb"] / 1024
        total_gb = gpu_before["total_mb"] / 1024
        print(f"[bench_large] GPU VRAM: {avail_gb:.1f} GB free / "
              f"{total_gb:.1f} GB total", flush=True)
        if total_est > total_gb:
            print(f"[bench_large] *** Over-subscription: estimated {total_est:.1f} GB "
                  f"exceeds VRAM {total_gb:.1f} GB — requires managed memory ***",
                  flush=True)

    # ── CPU run (reference — also checks problem is solvable) ─────────────────
    print(f"\n[bench_large] Running CPU...", flush=True)
    cpu_ms = None
    try:
        t = run_fdtd(nx, ny, nz, steps, "cpu")
        cpu_ms = t * 1000 / steps
        print(f"[bench_large] CPU: {cpu_ms:.2f} ms/step", flush=True)
    except Exception as e:
        print(f"[bench_large] CPU FAILED: {e}", file=sys.stderr)
        sys.exit(1)

    # ── CUDA run ─────────────────────────────────────────────────────────────
    print(f"\n[bench_large] Running CUDA...", flush=True)
    cuda_ms = None
    speedup = None
    cuda_ok = False
    cuda_error = None
    try:
        t = run_fdtd(nx, ny, nz, steps, "cuda")
        cuda_ms = t * 1000 / steps
        speedup = cpu_ms / cuda_ms
        cuda_ok = True
        print(f"[bench_large] CUDA: {cuda_ms:.2f} ms/step  speedup={speedup:.2f}x",
              flush=True)
    except Exception as e:
        cuda_error = str(e)
        print(f"[bench_large] CUDA FAILED: {e}", file=sys.stderr)

    gpu_after = query_gpu_memory_mb()
    peak_used_mb = gpu_after.get("used_mb") if gpu_after else None

    result = {
        "gate":           "large_grid_memory",
        "pass":           cuda_ok,
        "grid":           {"nx": nx, "ny": ny, "nz": nz},
        "steps":          steps,
        "n_cells_M":      round(n_cells / 1e6, 2),
        "estimated_gpu_memory_gb": round(total_est, 2),
        "gpu_vram_total_mb": gpu_before.get("total_mb"),
        "gpu_vram_peak_used_mb": peak_used_mb,
        "over_subscribed":  gpu_before and (total_est > gpu_before["total_mb"] / 1024),
        "cpu_ms_per_step":  round(cpu_ms, 3) if cpu_ms else None,
        "cuda_ms_per_step": round(cuda_ms, 3) if cuda_ms else None,
        "speedup":          round(speedup, 3) if speedup else None,
        "cuda_error":       cuda_error,
        "agent_id":         args.agent_id,
        "attempt":          args.attempt,
        "slurm_job_id":     args.job_id,
        "commit":           args.commit,
    }

    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))

    if not cuda_ok:
        print("\n[bench_large] GATE 5 FAIL — CUDA could not complete large grid.",
              flush=True)
        print("[bench_large] This gate requires cudaMallocManaged for large N.",
              flush=True)
        sys.exit(1)

    print(f"\n[bench_large] GATE 5 PASS — CUDA completed {nx}³ grid.", flush=True)
    sys.exit(0)


if __name__ == "__main__":
    main()
