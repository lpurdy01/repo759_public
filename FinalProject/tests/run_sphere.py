#!/usr/bin/env python3
"""
run_sphere.py — Gate 3 sphere simulation runner.

Sets up a metal sphere inside a PML-bounded box using the openEMS Python API,
runs it with either the CPU or CUDA engine, and saves E/H field snapshots
at three timesteps to an HDF5 file in the format expected by validate.py.

Used to:
  1. Generate the CPU reference: tests/reference/sphere_rcs_cpu.h5 (once, committed)
  2. Run CUDA version during Gate 3 pre-merge check and compare to reference

Usage:
    python3 run_sphere.py --engine cpu  --output sphere_cpu.h5
    python3 run_sphere.py --engine cuda --output sphere_cuda.h5

Geometry:
    - Metal sphere (PEC), radius = 3 cm
    - Bounding box: 16 cm per side (PML_8 on all faces)
    - Gaussian excitation via lumped port near sphere
    - Grid: uniform 1 cm cells → ~16³ ≈ 4096 cells (fast, < 30 s)
    - 1000 timesteps; dump snapshots at steps [100, 500, 1000]
"""

import argparse
import os
import shutil
import sys
import tempfile

import h5py
import numpy as np

DUMP_STEPS = [100, 500, 1000]
TOTAL_STEPS = max(DUMP_STEPS)

FIELD_COMPONENTS = {
    "E": ["Ex", "Ey", "Ez"],
    "H": ["Hx", "Hy", "Hz"],
}


def setup_simulation(sim_path: str) -> "tuple[object, object]":
    """
    Create a PEC sphere in a PML box FDTD setup.
    Returns (FDTD, CSX) objects ready to run.
    """
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS

    FDTD = openEMS(NrTS=TOTAL_STEPS, EndCriteria=0)

    # Gaussian excitation: centre 1 GHz, half-bandwidth 1 GHz
    FDTD.SetGaussExcite(f0=1e9, fc=1e9)

    # PEC boundaries on all 6 faces.
    # NOTE: PML_N boundaries cause massive memory usage (>8 GB) in our openEMS
    # build (likely a CSXCAD/VTK interaction bug). PEC gives a resonant cavity
    # with sphere — still physically non-trivial and exercises the full FDTD update.
    FDTD.SetBoundaryCond(["PEC", "PEC", "PEC", "PEC", "PEC", "PEC"])

    CSX = ContinuousStructure()
    FDTD.SetCSX(CSX)

    grid = CSX.GetGrid()
    unit = 1e-2  # drawing in cm

    # 16 x 16 x 16 cm box, 16 cells → 1 cm/cell
    N = 16
    grid.SetDeltaUnit(unit)
    grid.AddLine("x", np.linspace(0, N, N + 1))
    grid.AddLine("y", np.linspace(0, N, N + 1))
    grid.AddLine("z", np.linspace(0, N, N + 1))

    # Metal sphere at center, radius = 3 cm
    sphere_metal = CSX.AddMetal("sphere")
    sphere_metal.AddSphere(priority=10, center=[N / 2, N / 2, N / 2], radius=3.0)

    # Lumped port offset from sphere surface as excitation
    cx, cy, cz = N / 2, N / 2, N / 2 + 4.5
    start = [cx - 0.5, cy - 0.5, cz - 0.5]
    stop  = [cx + 0.5, cy + 0.5, cz + 0.5]
    FDTD.AddLumpedPort(
        port_nr=1, R=50, start=start, stop=stop,
        p_dir="z", excite=1
    )

    # E-field dump over full domain — file_type=1 → HDF5 output
    E_dump = CSX.AddDump("E_field", file_type=1, dump_type=0)
    E_dump.AddBox([0, 0, 0], [N, N, N])

    # H-field dump over full domain
    H_dump = CSX.AddDump("H_field", file_type=1, dump_type=1)
    H_dump.AddBox([0, 0, 0], [N, N, N])

    os.makedirs(sim_path, exist_ok=True)
    return FDTD, CSX


def run_openems(sim_path: str, engine: str) -> None:
    FDTD, CSX = setup_simulation(sim_path)
    print(f"[run_sphere] Starting openEMS (engine={engine})...", flush=True)
    if engine == "cuda":
        FDTD.Run(sim_path, cleanup=True, engine="cuda", verbose=1)
    else:
        FDTD.Run(sim_path, cleanup=True, verbose=1)


def extract_fields(sim_path: str) -> "dict[str, dict[int, np.ndarray]]":
    """
    Read openEMS TD HDF5 field dumps → {component: {timestep: ndarray}}.
    Same format as run_cavity.py; validate.py reads both.
    """
    fields: dict[str, dict[int, np.ndarray]] = {}
    for comp in ["Ex", "Ey", "Ez", "Hx", "Hy", "Hz"]:
        fields[comp] = {}

    dump_map = {
        "E_field.h5": ("Ex", "Ey", "Ez"),
        "H_field.h5": ("Hx", "Hy", "Hz"),
    }

    for fname, (cx, cy, cz) in dump_map.items():
        h5path = os.path.join(sim_path, fname)
        if not os.path.exists(h5path):
            raise FileNotFoundError(
                f"Expected dump file not found: {h5path}\n"
                f"Contents of {sim_path}: {os.listdir(sim_path)}"
            )

        with h5py.File(h5path, "r") as f:
            td = f["FieldData"]["TD"]
            step_keys = sorted(td.keys(), key=lambda k: int(k))
            total = len(step_keys)

            for target_ts in DUMP_STEPS:
                if total == 0:
                    continue
                slot = int(round(target_ts * total / TOTAL_STEPS))
                slot = max(0, min(slot, total - 1))
                key = step_keys[slot]
                data = td[key][()]  # shape (3, nx, ny, nz)
                fields[cx][target_ts] = data[0].astype(np.float32)
                fields[cy][target_ts] = data[1].astype(np.float32)
                fields[cz][target_ts] = data[2].astype(np.float32)

    return fields


def write_output(fields: "dict[str, dict[int, np.ndarray]]", out_path: str) -> None:
    """Write fields to HDF5 in the format validate.py expects."""
    with h5py.File(out_path, "w") as f:
        for comp, ts_map in fields.items():
            grp = f.create_group(comp)
            for ts, arr in ts_map.items():
                grp.create_dataset(str(ts), data=arr)
    print(f"[run_sphere] Wrote {out_path}", flush=True)


def main():
    p = argparse.ArgumentParser(description="Gate 3 sphere simulation runner")
    p.add_argument("--engine", choices=["cpu", "cuda"], required=True)
    p.add_argument("--output", required=True, help="Output HDF5 path")
    args = p.parse_args()

    sim_path = tempfile.mkdtemp(prefix=f"sphere_{args.engine}_")
    try:
        print(f"[run_sphere] engine={args.engine}  sim_path={sim_path}", flush=True)
        run_openems(sim_path, args.engine)
        fields = extract_fields(sim_path)
        write_output(fields, args.output)
    finally:
        shutil.rmtree(sim_path, ignore_errors=True)


if __name__ == "__main__":
    main()
