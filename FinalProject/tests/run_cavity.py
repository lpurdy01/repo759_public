#!/usr/bin/env python3
"""
run_cavity.py — Gate 2 cavity simulation runner.

Sets up a simple air-filled metal cavity using the openEMS Python API,
runs it with either the CPU or CUDA engine, and saves E/H field snapshots
at three timesteps to an HDF5 file in the format expected by validate.py.

Usage:
    python3 run_cavity.py --engine cpu  --output cpu_fields.h5
    python3 run_cavity.py --engine cuda --output cuda_fields.h5

Requirements (Euler Slurm environment):
    - singularity exec --nv <image> python3 run_cavity.py ...
    - openEMS Python bindings installed (via openEMS-Project build)
    - For --engine cuda: openEMS binary built with CMakeLists.patch applied

Cavity design:
    - Air-filled rectangular box, PEC walls on all 6 faces
    - 30 x 30 x 30 Yee cells, dx=dy=dz=1 cm (30 cm box)
    - Lowest resonant mode (TE101): f = c/(2*0.30) ≈ 500 MHz
    - Gaussian source: center 1 GHz, half-bandwidth 1 GHz (covers 0–2 GHz)
    - 500 timesteps; dump snapshots at steps [100, 250, 500]
"""

import argparse
import os
import shutil
import sys
import tempfile

import h5py
import numpy as np

# Timesteps at which to capture field snapshots for validate.py
# Must match the example in PLAN.md gate2_result.json
DUMP_STEPS = [100, 500, 1000]
TOTAL_STEPS = max(DUMP_STEPS)  # 1000

FIELD_COMPONENTS = {
    "E": ["Ex", "Ey", "Ez"],
    "H": ["Hx", "Hy", "Hz"],
}



def setup_simulation(sim_path: str) -> "tuple[object, object]":
    """
    Create a simple metal cavity FDTD setup.
    Returns (FDTD, CSX) objects ready to run.
    """
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS

    c0 = 299792458.0  # m/s

    FDTD = openEMS(NrTS=TOTAL_STEPS, EndCriteria=0)  # EndCriteria=0: run all steps

    # Gaussian excitation: centre 1 GHz, half-bandwidth 1 GHz
    FDTD.SetGaussExcite(f0=1e9, fc=1e9)

    # PEC walls on all 6 faces (boundary type 0 = PEC)
    FDTD.SetBoundaryCond(["PEC", "PEC", "PEC", "PEC", "PEC", "PEC"])

    CSX = ContinuousStructure()
    FDTD.SetCSX(CSX)

    grid = CSX.GetGrid()
    unit = 1e-2  # drawing in cm

    # 30 x 30 x 30 cm box, 30 cells → 1 cm/cell
    N = 30
    grid.SetDeltaUnit(unit)
    grid.AddLine("x", np.linspace(0, N, N + 1))
    grid.AddLine("y", np.linspace(0, N, N + 1))
    grid.AddLine("z", np.linspace(0, N, N + 1))

    # Lumped port at the center cell as excitation source
    cx, cy, cz = N / 2, N / 2, N / 2
    start = [cx - 0.5, cy - 0.5, cz - 0.5]
    stop  = [cx + 0.5, cy + 0.5, cz + 0.5]
    FDTD.AddLumpedPort(
        port_nr=1, R=50, start=start, stop=stop,
        p_dir="z", excite=1
    )

    # E-field dump over full domain — file_type=1 → HDF5 output
    E_dump = CSX.AddDump("E_field", file_type=1, dump_type=0)  # HDF5, E-field
    E_dump.AddBox([0, 0, 0], [N, N, N])

    # H-field dump over full domain
    H_dump = CSX.AddDump("H_field", file_type=1, dump_type=1)  # HDF5, H-field
    H_dump.AddBox([0, 0, 0], [N, N, N])

    os.makedirs(sim_path, exist_ok=True)
    return FDTD, CSX


def run_openems(sim_path: str, engine: str) -> None:
    """
    Run the openEMS FDTD simulation via the Python library API.

    The openEMS Python Run() method accepts keyword args that map to command-line
    options (replace dashes with underscores).  Passing engine="cuda" selects the
    CUDA engine; omitting it uses the default multithreaded SSE engine.

    Field dumps (E_field.h5, H_field.h5) are written into sim_path by openEMS
    and are later read by extract_fields().
    """
    FDTD, CSX = setup_simulation(sim_path)

    print(f"[run_cavity] Starting openEMS (engine={engine})...", flush=True)
    if engine == "cuda":
        FDTD.Run(sim_path, cleanup=True, engine="cuda", verbose=1)
    else:
        FDTD.Run(sim_path, cleanup=True, verbose=1)


def extract_fields(sim_path: str) -> "dict[str, dict[int, np.ndarray]]":
    """
    Read openEMS time-domain HDF5 field dumps and return
    {component: {timestep: ndarray}}.

    openEMS TD dump structure (file_type=1 / HDF5):
      {sim_path}/{dumpname}.h5
        /FieldData/TD/{step_idx_8digit}  — dataset shape (3, nx, ny, nz)
          axis 0: x-component, y-component, z-component

    Step keys are zero-padded 8-digit integers (e.g. "00000000", "00000003").
    The subsampling interval is determined by openEMS; we map DUMP_STEPS to
    the nearest recorded step by index.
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
            # Keys are zero-padded 8-digit strings like "00000000", "00000003"
            step_keys = sorted(td.keys(), key=lambda k: int(k))
            total = len(step_keys)

            # Map each requested DUMP_STEP to the nearest recorded step by index
            for target_ts in DUMP_STEPS:
                if total == 0:
                    continue
                slot = int(round(target_ts * total / TOTAL_STEPS))
                slot = max(0, min(slot, total - 1))
                key = step_keys[slot]

                # Dataset shape: (3, nx, ny, nz) — axis 0 = field component
                data = td[key][()]  # numpy array shape (3, nx, ny, nz)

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
    print(f"[run_cavity] Wrote {out_path}", flush=True)


def main():
    p = argparse.ArgumentParser(description="Gate 2 cavity simulation runner")
    p.add_argument("--engine", choices=["cpu", "cuda"], required=True)
    p.add_argument("--output", required=True, help="Output HDF5 path")
    args = p.parse_args()

    sim_path = tempfile.mkdtemp(prefix=f"cavity_{args.engine}_")
    try:
        print(f"[run_cavity] engine={args.engine}  sim_path={sim_path}", flush=True)
        run_openems(sim_path, args.engine)
        fields = extract_fields(sim_path)
        write_output(fields, args.output)
    finally:
        shutil.rmtree(sim_path, ignore_errors=True)


if __name__ == "__main__":
    main()
