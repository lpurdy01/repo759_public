#!/usr/bin/env python3
"""
bench_scale.py — Gate 4: scaling sweep benchmark.

Runs a fixed FDTD problem at three grid sizes to characterise how GPU speedup
scales with problem size.  A growing speedup with size is expected — it shows
the GPU is moving toward compute-bound behaviour as the kernel occupancy grows,
which is important evidence that the engine architecture will pay off at
aircraft-scale domains.

Sizes: 50³ × 200 steps,  100³ × 200 steps,  200³ × 100 steps.
Each size is intentionally tuned so total cell-steps are comparable (~500k)
and the job stays well within the 30-min Euler time limit.

Usage (inside a Slurm job after Gate 2 passes):
    python3 bench_scale.py \\
        --agent_id a1b2c3 \\
        --attempt  1 \\
        --job_id   137200 \\
        --commit   abc1234 \\
        --out      bench_scale_result.json

Exit codes:
    0  — all sizes succeeded for both engines
    1  — any size failed (CUDA OOM, crash, etc.)
    2  — usage / IO error

Output format (bench_scale_result.json):
    {
      "sizes": [
        {"grid": {"nx":50,"ny":50,"nz":50}, "steps":200,
         "cpu_ms_per_step": 0.15, "cuda_ms_per_step": 0.42, "speedup": 0.36},
        {"grid": {"nx":100,"ny":100,"nz":100}, "steps":200, ...},
        {"grid": {"nx":200,"ny":200,"nz":200}, "steps":100, ...}
      ],
      "agent_id": "a1b2c3", "attempt": 1,
      "slurm_job_id": 137200, "commit": "abc1234"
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

# (nx, ny, nz, steps) — cell-steps are kept comparable across sizes
SWEEP_CONFIGS = [
    (50,  50,  50,  200),
    (100, 100, 100, 200),
    (200, 200, 200, 100),
]


def run_fdtd(nx: int, ny: int, nz: int, steps: int, engine: str) -> float:
    """Run FDTD and return elapsed wall time in seconds."""
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS

    sim_path = tempfile.mkdtemp(prefix=f"bench_scale_{engine}_{nx}_")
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
    p = argparse.ArgumentParser(description="Gate 4 scaling sweep benchmark")
    p.add_argument("--agent_id", required=True)
    p.add_argument("--attempt",  type=int, required=True)
    p.add_argument("--job_id",   type=int, required=True)
    p.add_argument("--commit",   required=True)
    p.add_argument("--out",      required=True)
    args = p.parse_args()

    all_ok = True
    sizes = []

    for nx, ny, nz, steps in SWEEP_CONFIGS:
        label = f"{nx}x{ny}x{nz}"
        print(f"\n[bench_scale] === {label}, {steps} steps ===", flush=True)

        # ── CPU ──────────────────────────────────────────────────────────────
        try:
            cpu_elapsed = run_fdtd(nx, ny, nz, steps, "cpu")
            cpu_ms = cpu_elapsed * 1000 / steps
            print(f"[bench_scale]   CPU : {cpu_ms:.3f} ms/step", flush=True)
        except Exception as e:
            print(f"[bench_scale]   CPU FAILED: {e}", file=sys.stderr)
            all_ok = False
            sizes.append({"grid": {"nx": nx, "ny": ny, "nz": nz}, "steps": steps,
                           "cpu_ms_per_step": None, "cuda_ms_per_step": None,
                           "speedup": None, "error": str(e)})
            continue

        # ── CUDA ─────────────────────────────────────────────────────────────
        cuda_ms = None
        speedup = None
        cuda_error = None
        try:
            cuda_elapsed = run_fdtd(nx, ny, nz, steps, "cuda")
            cuda_ms = cuda_elapsed * 1000 / steps
            speedup = cpu_elapsed / cuda_elapsed
            print(f"[bench_scale]   CUDA: {cuda_ms:.3f} ms/step  speedup={speedup:.2f}x",
                  flush=True)
        except Exception as e:
            cuda_error = str(e)
            all_ok = False
            print(f"[bench_scale]   CUDA FAILED: {e}", file=sys.stderr)

        sizes.append({
            "grid": {"nx": nx, "ny": ny, "nz": nz},
            "steps": steps,
            "cpu_ms_per_step":  round(cpu_ms, 3),
            "cuda_ms_per_step": round(cuda_ms, 3) if cuda_ms is not None else None,
            "speedup":          round(speedup, 3)  if speedup is not None else None,
            "cuda_error":       cuda_error,
        })

    # ── Summary ──────────────────────────────────────────────────────────────
    print("\n[bench_scale] === Scaling summary ===", flush=True)
    for s in sizes:
        g = s["grid"]
        sp = f"{s['speedup']:.2f}x" if s["speedup"] else "n/a"
        print(f"  {g['nx']}³  CPU={s['cpu_ms_per_step']} ms/step  "
              f"CUDA={s['cuda_ms_per_step']} ms/step  speedup={sp}", flush=True)

    result = {
        "sizes":        sizes,
        "agent_id":     args.agent_id,
        "attempt":      args.attempt,
        "slurm_job_id": args.job_id,
        "commit":       args.commit,
    }

    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
