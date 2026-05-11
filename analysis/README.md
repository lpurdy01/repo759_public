# Profiling and Analysis Infrastructure

This directory contains the reusable part of the private repo's CUDA
performance-analysis tooling.

Included:

- `lib/gpu_specs.py` — GPU hardware-spec helpers.
- `lib/theoretical.py` — roofline and occupancy calculations.
- `lib/parse_ncu.py` — Nsight Compute CSV/text parsing helpers.
- `lib/roofline.py` — roofline plotting utilities.
- `lib/report.py` — small HTML report-generation helpers.
- `agent_guide.md` — agent-facing guide for running and interpreting profiling.

Omitted:

- homework-specific profiling targets;
- homework kernels;
- generated private profiler outputs;
- assignment-specific reports.

The final project contains public benchmark data, plots, and plotting scripts
under `../FinalProject/results/` and `../FinalProject/scripts/`.
