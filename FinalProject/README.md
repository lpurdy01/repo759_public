# CUDA-Accelerated FDTD Solver for openEMS

This repository is a public extraction of a CUDA backend, reproducibility
scripts, benchmark results, and agentic optimization infrastructure for
accelerating openEMS FDTD electromagnetic simulations.

The project implements `Engine_CUDA`, a drop-in CUDA replacement for the
openEMS CPU FDTD engine. The best merged iteration achieved a 2.107x speedup on
a 100^3 cavity benchmark, after starting from an initial prototype that was
about 11x slower than the CPU baseline.

The private course repository also contained a broader homework workflow:
attribution records, transcript capture, Slurm execution notes, and CUDA
profiling infrastructure. The public version describes that methodology without
including homework solutions or course-only materials. See
[`../docs/homework-workflow.md`](../docs/homework-workflow.md).

## What is included

- `openems_cuda/` — CUDA engine source, openEMS patch, and local compile stubs.
- `tests/` — benchmark and validation harnesses.
- `scripts/` — Slurm setup, build, plotting, and demo scripts.
- `results/` — machine-readable benchmark summaries and generated figures.
- `report_work/drafts/template_aligned_report.md` — final report source.
- `report_work/build/final_report_draft.pdf` — generated final report PDF.
- `swarm/`, `gateway/`, `codex_security/` — agentic optimization infrastructure
  and safety boundary used for iterative CUDA optimization.
- `proposals/` — optimization proposal and result history.
- `../docs/homework-workflow.md` — description of the private attribution,
  transcript capture, and homework process infrastructure.

## What is Euler?

Euler is the University of Wisconsin-Madison College of Engineering HPC cluster
used for the original experiments. It provides the Slurm scheduler, CUDA-capable
GPU nodes, shared home directories, and module environment used by the scripts in
this repository.

Euler is not part of openEMS or this CUDA backend. It is just the cluster where
the work was developed and benchmarked. The project should be transportable to
other Slurm-based GPU clusters, but the scripts will need small site-specific
edits such as:

- changing the SSH host alias from `euler` to your cluster login host;
- changing Slurm options like `--partition`, `--gres`, `--time`, and module
  names;
- adjusting install paths such as `~/opt/openEMS` and `~/repos/repo759_public`;
- replacing Euler-specific CUDA/CMake module versions with the versions
  available on your cluster.

The important portability rule is architectural: compile, benchmark, and run
custom simulation code through Slurm jobs on GPU compute nodes. The setup scripts
avoid compiling on the login node because that was required by Euler policy, and
it is also good practice on most shared clusters.

## Quick Demo on UW-Madison Euler

From an Euler login node:

```bash
bash ~/repos/repo759_public/FinalProject/scripts/euler_setup.sh
# wait for the submitted build and Python install jobs
cd ~/repos/repo759_public/FinalProject
sbatch scripts/demo.slurm
```

The demo runs a CUDA-vs-CPU correctness check and a 100^3 performance benchmark.
All compilation and custom code execution is submitted through Slurm.

## Final Report

The final report source of truth is
[`report_work/drafts/template_aligned_report.md`](report_work/drafts/template_aligned_report.md).
The generated PDF is
[`report_work/build/final_report_draft.pdf`](report_work/build/final_report_draft.pdf).

Older planning notes, previous report drafts, and development artifacts are
represented by `report_work/deprecated/README.md`.

## License

This repository is licensed under the BSD 3-Clause License. See
[`../LICENSE`](../LICENSE).

Upstream projects and external dependencies, including openEMS and CSXCAD,
retain their own licenses.
