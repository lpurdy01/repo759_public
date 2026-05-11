#!/usr/bin/env python3
"""
run_plane.py — Gate 6 plane RCS simulation runner.

Sets up a plane wave scattering simulation around an aluminium aircraft model
imported from an STL file, runs it with either the CPU or CUDA engine, and
saves E/H field snapshots at three timesteps to an HDF5 file.

This is a milestone-level gate (not run on every agent iteration) that tests
the CUDA engine against a realistic EM problem:
  - STL polyhedron geometry (lossy metal — exercises material parameter lookup)
  - PML_8 absorbing boundaries (exercises boundary extension field access)
  - Plane wave excitation (exercises excitation extension)

These extensions all call Set/GetVolt/Curr, which stresses the dirty-flag
synchronisation and (later) the managed-memory prefetch logic in ways that
the simple cavity simulation does not.

Design parameters (conservative for Slurm instruction partition):
  - SimBox: 1.2 m × 1.2 m × 1.2 m
  - f_stop: 600 MHz → λ_min = 0.5 m → λ/20 resolution = 25 mm
  - Cells: ~48³ base + PML_8 → ~64³ ≈ 260k cells
  - Steps: 750
  - STL: little_plane_asci_mesh.stl (aluminium, ~0.16–0.32 m after scaling)
  - No NF2FF box (avoids the VTK/memory issue seen in Gate 3)

Usage:
    python3 run_plane.py \\
        --engine cpu  --output cpu_plane.h5 \\
        --stl_path /path/to/little_plane_asci_mesh.stl

    python3 run_plane.py \\
        --engine cuda --output cuda_plane.h5 \\
        --stl_path /path/to/little_plane_asci_mesh.stl

Requirements:
    - openEMS Python bindings with CUDA engine (--engine cuda)
    - h5py, numpy
"""

import argparse
import os
import shutil
import sys
import tempfile

import h5py
import numpy as np

# Timesteps for field snapshot capture (must match validate_plane.py)
DUMP_STEPS  = [150, 400, 750]
TOTAL_STEPS = max(DUMP_STEPS)   # 750

# Physical parameters
C0       = 299792458.0    # m/s
F_START  = 50e6           # Hz
F_STOP   = 600e6          # Hz
F_CENTER = 0.5 * (F_START + F_STOP)
F_BW     = 0.5 * (F_STOP - F_START)

# Mesh and box dimensions
RESOLUTION = C0 / F_STOP / 20   # ~25 mm at 600 MHz
SIMBOX     = 1.2                 # metres per side

# STL transform: scale from mm origin to metres and position in centre of box.
# Vertices in the STL are ~1e-10 to ~0.04 m.  Scale × 4 gives ~0.16 m max.
# Rotate so nose points +x, translate to roughly centre the model.
STL_TRANSFORM = {
    "Scale":     [4.0, 4.0, 4.0],
    "Rotate":    [0.0, -90.0, -30.0],
    "Translate": [0.05, -0.02, 0.0],
}

# Aluminium conductivity
ALUMINIUM = {"kappa": 3.77e7}


def setup_simulation(sim_path: str, stl_path: str):
    """Return (FDTD, CSX) configured for the plane RCS test."""
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS

    FDTD = openEMS(NrTS=TOTAL_STEPS, EndCriteria=0)
    FDTD.SetGaussExcite(f0=F_CENTER, fc=F_BW)
    FDTD.SetBoundaryCond(["PML_8"] * 6)

    CSX = ContinuousStructure()
    FDTD.SetCSX(CSX)

    grid = CSX.GetGrid()
    half = SIMBOX / 2.0
    grid.AddLine("x", [-half, 0, half])
    grid.AddLine("y", [-half, 0, half])
    grid.AddLine("z", [-half, 0, half])
    grid.SmoothMeshLines("x", RESOLUTION)
    grid.SmoothMeshLines("y", RESOLUTION)
    grid.SmoothMeshLines("z", RESOLUTION)

    # ── STL aircraft ──────────────────────────────────────────────────────────
    mat = CSX.AddMaterial("aircraft", **ALUMINIUM)
    poly = mat.AddPolyhedronReader(stl_path)
    poly.ReadFile()
    poly.SetPriority(10)
    poly.AddTransform("Scale",     STL_TRANSFORM["Scale"])
    poly.AddTransform("RotateAxis", "y", STL_TRANSFORM["Rotate"][1])
    poly.AddTransform("RotateAxis", "z", STL_TRANSFORM["Rotate"][2])
    poly.AddTransform("Translate",  STL_TRANSFORM["Translate"])

    # ── Plane wave excitation: +x direction, Ez polarisation ─────────────────
    pw = CSX.AddExcitation("plane_wave", exc_type=10, exc_val=[0, 0, 1])
    pw.SetPropagationDir([1, 0, 0])
    pw.SetFrequency(F_CENTER)
    pw_box = SIMBOX * 0.4   # excitation region, inside PML
    pw.AddBox([-pw_box/2]*3, [pw_box/2]*3)

    # ── E / H field dumps over the full inner domain ──────────────────────────
    inner = SIMBOX * 0.45   # slightly inside PML
    E_dump = CSX.AddDump("E_field", file_type=1, dump_type=0)
    E_dump.AddBox([-inner]*3, [inner]*3)

    H_dump = CSX.AddDump("H_field", file_type=1, dump_type=1)
    H_dump.AddBox([-inner]*3, [inner]*3)

    os.makedirs(sim_path, exist_ok=True)
    return FDTD, CSX


def run_openems(sim_path: str, stl_path: str, engine: str) -> None:
    """Run openEMS and write field dumps into sim_path."""
    # openEMS requires the STL to be in the sim directory (relative path lookup)
    stl_local = os.path.join(sim_path, os.path.basename(stl_path))
    if not os.path.exists(stl_local):
        shutil.copy2(stl_path, stl_local)

    FDTD, CSX = setup_simulation(sim_path, stl_local)
    print(f"[run_plane] Starting openEMS engine={engine}  steps={TOTAL_STEPS}",
          flush=True)
    if engine == "cuda":
        FDTD.Run(sim_path, cleanup=True, engine="cuda", verbose=1)
    else:
        FDTD.Run(sim_path, cleanup=True, verbose=1)


def extract_fields(sim_path: str) -> dict:
    """Read HDF5 field dumps → {component: {timestep: ndarray}}.

    Same logic as run_cavity.py — see that file for HDF5 layout docs.
    """
    fields = {c: {} for c in ["Ex", "Ey", "Ez", "Hx", "Hy", "Hz"]}
    dump_map = {
        "E_field.h5": ("Ex", "Ey", "Ez"),
        "H_field.h5": ("Hx", "Hy", "Hz"),
    }
    for fname, (cx, cy, cz) in dump_map.items():
        h5path = os.path.join(sim_path, fname)
        if not os.path.exists(h5path):
            raise FileNotFoundError(
                f"Expected dump not found: {h5path}\n"
                f"Contents: {os.listdir(sim_path)}"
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
                data = td[step_keys[slot]][()]   # shape (3, nx, ny, nz)
                fields[cx][target_ts] = data[0].astype(np.float32)
                fields[cy][target_ts] = data[1].astype(np.float32)
                fields[cz][target_ts] = data[2].astype(np.float32)
    return fields


def write_output(fields: dict, out_path: str) -> None:
    with h5py.File(out_path, "w") as f:
        for comp, ts_map in fields.items():
            grp = f.create_group(comp)
            for ts, arr in ts_map.items():
                grp.create_dataset(str(ts), data=arr)
    print(f"[run_plane] Wrote {out_path}", flush=True)


def main():
    p = argparse.ArgumentParser(description="Gate 6 plane RCS simulation runner")
    p.add_argument("--engine",   choices=["cpu", "cuda"], required=True)
    p.add_argument("--output",   required=True, help="Output HDF5 path")
    p.add_argument("--stl_path", required=True, help="Path to little_plane_asci_mesh.stl")
    args = p.parse_args()

    if not os.path.exists(args.stl_path):
        print(f"ERROR: STL not found: {args.stl_path}", file=sys.stderr)
        sys.exit(2)

    sim_path = tempfile.mkdtemp(prefix=f"plane_{args.engine}_")
    try:
        print(f"[run_plane] engine={args.engine}  sim_path={sim_path}", flush=True)
        run_openems(sim_path, args.stl_path, args.engine)
        fields = extract_fields(sim_path)
        write_output(fields, args.output)
    finally:
        shutil.rmtree(sim_path, ignore_errors=True)


if __name__ == "__main__":
    main()
