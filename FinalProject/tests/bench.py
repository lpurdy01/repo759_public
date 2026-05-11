#!/usr/bin/env python3
"""
bench.py — Milestone 5 performance benchmark.

Runs a fixed-size FDTD problem through both the CPU and CUDA engines,
measures wall time per timestep for each, and writes bench_result.json.

Uses the openEMS Python API directly (no subprocess) so field dumps and
engine selection work correctly with the installed Python bindings.

Usage (inside Slurm job, after Gate 2 passes):
    python3 bench.py \
        --nx 100 --ny 100 --nz 100 --steps 1000 \
        --agent_id a1b2c3 \
        --attempt 1 \
        --job_id 137200 \
        --commit abc1234 \
        --out bench_result.json

Exit codes:
    0  — benchmark complete (both CPU and CUDA succeeded)
    1  — CUDA engine unavailable or run failed
    2  — usage / IO error

Output format (bench_result.json):
    {
      "grid": {"nx": 100, "ny": 100, "nz": 100},
      "steps": 1000,
      "cpu_ms_per_step": 14.3,
      "cuda_ms_per_step": 2.1,
      "speedup": 6.8,
      "agent_id": "a1b2c3",
      "attempt": 1,
      "slurm_job_id": 137200,
      "commit": "abc1234"
    }
"""

import argparse
import json
import os
import shutil
import sys
import tempfile
import time

import numpy as np


def run_fdtd(nx: int, ny: int, nz: int, steps: int, engine: str) -> float:
    """
    Run the FDTD simulation using the Python API and return elapsed wall time in seconds.
    engine: "cpu" or "cuda"
    """
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS

    sim_path = tempfile.mkdtemp(prefix=f"bench_{engine}_")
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
            p_dir="z", excite=1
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
    p = argparse.ArgumentParser(description="Gate 2 benchmark")
    p.add_argument("--nx", type=int, default=100)
    p.add_argument("--ny", type=int, default=100)
    p.add_argument("--nz", type=int, default=100)
    p.add_argument("--steps", type=int, default=1000)
    p.add_argument("--agent_id", required=True)
    p.add_argument("--attempt", type=int, required=True)
    p.add_argument("--job_id", type=int, required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args()

    # ── CPU run ──────────────────────────────────────────────────────────────
    print(f"[bench] CPU run: {args.nx}x{args.ny}x{args.nz}, {args.steps} steps", flush=True)
    try:
        cpu_elapsed = run_fdtd(args.nx, args.ny, args.nz, args.steps, "cpu")
        cpu_ms_per_step = cpu_elapsed * 1000 / args.steps
        print(f"[bench] CPU: {cpu_elapsed:.2f}s  ({cpu_ms_per_step:.2f} ms/step)", flush=True)
    except Exception as e:
        print(f"[bench] CPU run failed: {e}", file=sys.stderr)
        sys.exit(1)

    # ── CUDA run ─────────────────────────────────────────────────────────────
    print(f"[bench] CUDA run: {args.nx}x{args.ny}x{args.nz}, {args.steps} steps", flush=True)
    cuda_ms_per_step = None
    speedup = None
    cuda_error = None

    try:
        cuda_elapsed = run_fdtd(args.nx, args.ny, args.nz, args.steps, "cuda")
        cuda_ms_per_step = cuda_elapsed * 1000 / args.steps
        speedup = cpu_elapsed / cuda_elapsed
        print(f"[bench] CUDA: {cuda_elapsed:.2f}s  ({cuda_ms_per_step:.2f} ms/step)  "
              f"speedup={speedup:.2f}x", flush=True)
    except Exception as e:
        cuda_error = str(e)
        print(f"[bench] CUDA run failed (non-fatal): {e}", file=sys.stderr)

    # ── Write result ──────────────────────────────────────────────────────────
    result = {
        "grid": {"nx": args.nx, "ny": args.ny, "nz": args.nz},
        "steps": args.steps,
        "cpu_ms_per_step": round(cpu_ms_per_step, 3),
        "cuda_ms_per_step": round(cuda_ms_per_step, 3) if cuda_ms_per_step else None,
        "speedup": round(speedup, 3) if speedup else None,
        "cuda_error": cuda_error,
        "agent_id": args.agent_id,
        "attempt": args.attempt,
        "slurm_job_id": args.job_id,
        "commit": args.commit,
    }

    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))

    sys.exit(0 if cuda_ms_per_step is not None else 1)


if __name__ == "__main__":
    main()
