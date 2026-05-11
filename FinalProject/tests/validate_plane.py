#!/usr/bin/env python3
"""
validate_plane.py — Gate 6 correctness check: compare CUDA vs CPU field
snapshots from the plane RCS simulation.

Identical logic to validate.py (Gate 2) but tagged as gate="plane_rcs_comparison"
and uses a slightly more generous tolerance to account for PML numerical noise
(PML layers accumulate floating-point differences more than PEC boundaries).

Usage:
    python3 validate_plane.py \\
        --cpu  /path/to/cpu_plane.h5 \\
        --cuda /path/to/cuda_plane.h5 \\
        --agent_id a1b2c3 \\
        --attempt 1 \\
        --job_id 137200 \\
        --commit abc1234 \\
        --out gate6_result.json

Exit codes:
    0  — gate passes (max_rel_err < tolerance)
    1  — gate fails
    2  — usage / IO error
"""

import argparse
import json
import sys

import h5py
import numpy as np

# PML simulations accumulate small floating-point differences in the absorbing
# layer coefficients.  5e-3 is tight enough to catch real bugs while tolerating
# the PML-induced divergence between independent CPU and CUDA runs.
TOLERANCE = 5e-3

FIELD_COMPONENTS = ["Ex", "Ey", "Ez", "Hx", "Hy", "Hz"]


def load_snapshots(path: str) -> dict:
    out = {}
    with h5py.File(path, "r") as f:
        for comp in FIELD_COMPONENTS:
            if comp not in f:
                continue
            out[comp] = {}
            for ts_key in f[comp]:
                out[comp][int(ts_key)] = f[comp][ts_key][()]
    return out


def compare(cpu_path: str, cuda_path: str) -> dict:
    cpu  = load_snapshots(cpu_path)
    cuda = load_snapshots(cuda_path)

    components_checked = []
    timesteps_checked  = set()
    max_rel_err        = 0.0
    mean_rel_errs      = []
    failures           = []

    for comp in FIELD_COMPONENTS:
        if comp not in cpu:
            continue
        if comp not in cuda:
            failures.append(f"component {comp} missing from CUDA output")
            continue
        components_checked.append(comp)

        common = sorted(set(cpu[comp]) & set(cuda[comp]))
        if not common:
            failures.append(f"no common timesteps for {comp}")
            continue

        for ts in common:
            timesteps_checked.add(ts)
            cpu_arr  = cpu[comp][ts].astype(np.float64)
            cuda_arr = cuda[comp][ts].astype(np.float64)
            diff     = np.abs(cuda_arr - cpu_arr)
            ref_max  = np.max(np.abs(cpu_arr))
            if ref_max == 0.0:
                continue
            rel_err = np.max(diff) / ref_max
            mean_rel_errs.append(np.mean(diff) / ref_max)
            max_rel_err = max(max_rel_err, rel_err)
            if rel_err >= TOLERANCE:
                failures.append(
                    f"{comp} t={ts}: max_rel_err={rel_err:.3e} >= {TOLERANCE:.0e}"
                )

    passed = len(failures) == 0
    return {
        "gate":                "plane_rcs_comparison",
        "pass":                passed,
        "max_relative_error":  max_rel_err,
        "mean_relative_error": float(np.mean(mean_rel_errs)) if mean_rel_errs else 0.0,
        "tolerance":           TOLERANCE,
        "timesteps_checked":   sorted(timesteps_checked),
        "components_checked":  components_checked,
        "failures":            failures,
    }


def main():
    p = argparse.ArgumentParser(description="Gate 6 plane RCS field comparison")
    p.add_argument("--cpu",      required=True)
    p.add_argument("--cuda",     required=True)
    p.add_argument("--agent_id", required=True)
    p.add_argument("--attempt",  type=int, required=True)
    p.add_argument("--job_id",   type=int, required=True)
    p.add_argument("--commit",   required=True)
    p.add_argument("--out",      required=True)
    args = p.parse_args()

    try:
        result = compare(args.cpu, args.cuda)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)

    result["agent_id"]     = args.agent_id
    result["attempt"]      = args.attempt
    result["slurm_job_id"] = args.job_id
    result["commit"]       = args.commit

    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))

    sys.exit(0 if result["pass"] else 1)


if __name__ == "__main__":
    main()
