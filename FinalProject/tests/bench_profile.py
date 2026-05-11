#!/usr/bin/env python3
"""
bench_profile.py — Extension overhead profiling benchmark.

Measures per-grid-size wall time for CPU and CUDA engines, then derives
the non-kernel overhead fraction using known CUDA event timing from
bench_scale output.

Runs at 50³, 100³, 200³ and reports:
  - CPU wall time / step
  - CUDA wall time / step
  - GPU kernels / step (from CUDA events printed by engine)
  - Non-kernel overhead / step
  - Overhead %
  - Actual speedup vs kernel-only ceiling

Usage (inside Slurm job after openEMS build):
    python3 bench_profile.py \\
        --agent_id diag_profile \\
        --attempt   1 \\
        --job_id    137200 \\
        --commit    abc1234 \\
        --out       bench_profile_result.json

Output (bench_profile_result.json):
    {
      "sizes": [
        {
          "grid": {"nx":100, "ny":100, "nz":100},
          "steps": 200,
          "cpu_ms_per_step": 4.85,
          "cuda_ms_per_step": 2.88,
          "cuda_kernel_ms_per_step": 0.654,
          "cuda_overhead_ms_per_step": 2.226,
          "overhead_pct": 77.2,
          "kernel_ceiling_speedup": 7.4,
          "actual_speedup": 1.68
        }, ...
      ]
    }
"""

import argparse
import io
import json
import os
import shutil
import sys
import tempfile
import time

import numpy as np

SWEEP_CONFIGS = [
    (50,  50,  50,  200),
    (100, 100, 100, 200),
    (200, 200, 200,  50),
]


def build_sim(nx: int, ny: int, nz: int, steps: int):
    """Create and configure an openEMS FDTD object with AddLumpedPort."""
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS

    FDTD = openEMS(NrTS=steps, EndCriteria=0)
    FDTD.SetGaussExcite(f0=1e9, fc=1e9)
    FDTD.SetBoundaryCond(["PEC", "PEC", "PEC", "PEC", "PEC", "PEC"])

    CSX = ContinuousStructure()
    FDTD.SetCSX(CSX)

    grid = CSX.GetGrid()
    grid.SetDeltaUnit(1e-2)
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
    return FDTD


def run_engine(nx: int, ny: int, nz: int, steps: int, engine: str) -> float:
    """Run FDTD with given engine, return wall time in seconds."""
    sim_path = tempfile.mkdtemp(prefix=f"bprofile_{engine}_{nx}_")
    try:
        FDTD = build_sim(nx, ny, nz, steps)
        os.makedirs(sim_path, exist_ok=True)
        t0 = time.perf_counter()
        if engine == "cuda":
            FDTD.Run(sim_path, cleanup=True, engine="cuda", verbose=2)
        else:
            FDTD.Run(sim_path, cleanup=True, verbose=0)
        return time.perf_counter() - t0
    finally:
        shutil.rmtree(sim_path, ignore_errors=True)


def parse_kernel_times_from_log(log_path: str) -> dict:
    """
    Parse CUDA event timing from the engine_cuda.cu verbose log lines.
    Looks for patterns like:
      [CUDA] volt_kernel: X.XXX ms
      [CUDA] curr_kernel: X.XXX ms
      [CUDA] GPU subtotal: X.XXX ms
    Returns dict with ms values (None if not found).
    """
    timing = {
        "volt_kernel_ms": None,
        "curr_kernel_ms": None,
        "prefetch_dev_ms": None,
        "prefetch_host_ms": None,
        "gpu_subtotal_ms": None,
    }

    try:
        with open(log_path) as f:
            lines = f.readlines()
    except FileNotFoundError:
        return timing

    for line in lines:
        ll = line.lower()
        # Parse lines like "[CUDA] volt kernel: 0.277 ms (avg)"
        # or "volt_kernel=0.277ms" etc.
        def extract_ms(line):
            import re
            m = re.search(r'([\d]+\.[\d]+)\s*ms', line)
            if m:
                return float(m.group(1))
            return None

        if "volt" in ll and "kernel" in ll and "curr" not in ll:
            v = extract_ms(line)
            if v is not None:
                timing["volt_kernel_ms"] = v
        elif "curr" in ll and "kernel" in ll:
            v = extract_ms(line)
            if v is not None:
                timing["curr_kernel_ms"] = v
        elif "prefetch" in ll and ("dev" in ll or "device" in ll or "→d" in ll):
            v = extract_ms(line)
            if v is not None:
                timing["prefetch_dev_ms"] = v
        elif "prefetch" in ll and ("host" in ll or "cpu" in ll or "→h" in ll):
            v = extract_ms(line)
            if v is not None:
                timing["prefetch_host_ms"] = v
        elif "subtotal" in ll or ("gpu" in ll and "total" in ll):
            v = extract_ms(line)
            if v is not None:
                timing["gpu_subtotal_ms"] = v

    # Derive subtotal from parts if not explicitly printed
    if timing["gpu_subtotal_ms"] is None:
        parts = [timing.get("volt_kernel_ms"), timing.get("curr_kernel_ms")]
        if all(p is not None for p in parts):
            timing["gpu_subtotal_ms"] = sum(p for p in [
                timing.get("volt_kernel_ms", 0) or 0,
                timing.get("curr_kernel_ms", 0) or 0,
                timing.get("prefetch_dev_ms", 0) or 0,
                timing.get("prefetch_host_ms", 0) or 0,
            ])

    return timing


def run_cuda_with_log(nx: int, ny: int, nz: int, steps: int) -> tuple[float, dict]:
    """
    Run CUDA engine with verbose=2, capture stdout to a log file to extract
    CUDA event timing. Returns (wall_seconds, timing_dict).
    """
    import subprocess
    script = f"""
import numpy as np, tempfile, os, shutil, time, sys
from CSXCAD import ContinuousStructure
from openEMS import openEMS

nx,ny,nz,steps = {nx},{ny},{nz},{steps}
sim_path = tempfile.mkdtemp(prefix='bprofile_cuda_')
FDTD = openEMS(NrTS=steps, EndCriteria=0)
FDTD.SetGaussExcite(f0=1e9, fc=1e9)
FDTD.SetBoundaryCond(['PEC','PEC','PEC','PEC','PEC','PEC'])
CSX = ContinuousStructure()
FDTD.SetCSX(CSX)
grid = CSX.GetGrid()
grid.SetDeltaUnit(1e-2)
grid.AddLine('x', np.linspace(0,nx,nx+1))
grid.AddLine('y', np.linspace(0,ny,ny+1))
grid.AddLine('z', np.linspace(0,nz,nz+1))
cx,cy,cz = nx/2,ny/2,nz/2
FDTD.AddLumpedPort(port_nr=1,R=50,
    start=[cx-0.5,cy-0.5,cz-0.5],stop=[cx+0.5,cy+0.5,cz+0.5],
    p_dir='z',excite=1)
os.makedirs(sim_path,exist_ok=True)
t0=time.perf_counter()
FDTD.Run(sim_path,cleanup=True,engine='cuda',verbose=2)
elapsed=time.perf_counter()-t0
shutil.rmtree(sim_path,ignore_errors=True)
print(f'BPROFILE_WALL={{elapsed:.6f}}', flush=True)
"""
    env = os.environ.copy()
    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True, text=True, timeout=600,
        env=env
    )

    combined = result.stdout + result.stderr

    wall_time = None
    for line in combined.splitlines():
        if "BPROFILE_WALL=" in line:
            try:
                wall_time = float(line.split("=")[1].strip())
            except (ValueError, IndexError):
                pass

    # Write combined output to a temp file for kernel timing parsing
    tmp_log = tempfile.NamedTemporaryFile(mode='w', suffix='.log', delete=False)
    tmp_log.write(combined)
    tmp_log.close()
    timing = parse_kernel_times_from_log(tmp_log.name)
    os.unlink(tmp_log.name)

    # Print for debugging
    relevant = [l for l in combined.splitlines()
                if any(k in l.lower() for k in
                       ["kernel","prefetch","subtotal","cuda","volt","curr",
                        "bprofile_wall","ms","error","traceback","exception"])]
    print(f"\n[bench_profile] CUDA verbose output ({len(combined.splitlines())} lines):")
    for line in relevant[:40]:
        print(f"  {line}")
    if result.returncode != 0:
        print(f"[bench_profile] WARNING: subprocess exit code {result.returncode}")

    return wall_time, timing


def main():
    p = argparse.ArgumentParser(description="Extension overhead profiling benchmark")
    p.add_argument("--agent_id", required=True)
    p.add_argument("--attempt",  type=int, required=True)
    p.add_argument("--job_id",   type=int, required=True)
    p.add_argument("--commit",   required=True)
    p.add_argument("--out",      required=True)
    args = p.parse_args()

    sizes = []
    all_ok = True

    for nx, ny, nz, steps in SWEEP_CONFIGS:
        label = f"{nx}³"
        print(f"\n[bench_profile] ══════════ {label} ({nx*ny*nz//1000}k cells), {steps} steps ══════════", flush=True)

        # ── CPU baseline ────────────────────────────────────────────────────
        try:
            cpu_elapsed = run_engine(nx, ny, nz, steps, "cpu")
            cpu_ms = cpu_elapsed * 1000 / steps
            print(f"[bench_profile]   CPU: {cpu_ms:.3f} ms/step", flush=True)
        except Exception as e:
            print(f"[bench_profile]   CPU FAILED: {e}", file=sys.stderr)
            all_ok = False
            sizes.append({"grid": {"nx": nx, "ny": ny, "nz": nz}, "steps": steps, "error": str(e)})
            continue

        # ── CUDA with verbose log ────────────────────────────────────────────
        cuda_ms = None
        timing = {}
        try:
            cuda_elapsed, timing = run_cuda_with_log(nx, ny, nz, steps)
            if cuda_elapsed is not None:
                cuda_ms = cuda_elapsed * 1000 / steps
                print(f"[bench_profile]   CUDA total: {cuda_ms:.3f} ms/step", flush=True)
            else:
                print(f"[bench_profile]   CUDA: wall time parse failed", flush=True)
        except Exception as e:
            print(f"[bench_profile]   CUDA FAILED: {e}", file=sys.stderr)

        gpu_sub   = timing.get("gpu_subtotal_ms")
        overhead  = (cuda_ms - gpu_sub) if (cuda_ms and gpu_sub) else None
        ovhd_pct  = (overhead / cuda_ms * 100) if (cuda_ms and overhead) else None
        speedup   = (cpu_ms / cuda_ms) if cuda_ms else None
        ceiling   = (cpu_ms / gpu_sub) if gpu_sub else None

        if gpu_sub:
            print(f"[bench_profile]   GPU kernels: {gpu_sub:.3f} ms/step "
                  f"({gpu_sub/cuda_ms*100:.0f}% of CUDA)", flush=True)
            print(f"[bench_profile]   Overhead: {overhead:.3f} ms/step "
                  f"({ovhd_pct:.1f}%)", flush=True)
        if speedup:
            print(f"[bench_profile]   Actual speedup:  {speedup:.2f}×", flush=True)
        if ceiling:
            print(f"[bench_profile]   Kernel ceiling:  {ceiling:.1f}×", flush=True)

        sizes.append({
            "grid": {"nx": nx, "ny": ny, "nz": nz},
            "steps": steps,
            "cpu_ms_per_step":           round(cpu_ms, 3),
            "cuda_ms_per_step":          round(cuda_ms, 3) if cuda_ms else None,
            "cuda_kernel_ms_per_step":   round(gpu_sub, 3) if gpu_sub else None,
            "cuda_overhead_ms_per_step": round(overhead, 3) if overhead else None,
            "overhead_pct":              round(ovhd_pct, 1) if ovhd_pct else None,
            "kernel_ceiling_speedup":    round(ceiling, 2) if ceiling else None,
            "actual_speedup":            round(speedup, 3) if speedup else None,
            "volt_kernel_ms":            timing.get("volt_kernel_ms"),
            "curr_kernel_ms":            timing.get("curr_kernel_ms"),
            "prefetch_dev_ms":           timing.get("prefetch_dev_ms"),
            "prefetch_host_ms":          timing.get("prefetch_host_ms"),
        })

    result = {
        "sizes":        sizes,
        "agent_id":     args.agent_id,
        "attempt":      args.attempt,
        "slurm_job_id": args.job_id,
        "commit":       args.commit,
    }

    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)

    print("\n[bench_profile] ══════════════ FINAL JSON RESULT ══════════════")
    print(json.dumps(result, indent=2))

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
