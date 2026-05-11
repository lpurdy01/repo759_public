<div class="title-page">
<div class="course-title">Spring 2026 ME/CS/ECE759 Final Project Report</div>
<div class="university">University of Wisconsin-Madison</div>
<div class="project-title">CUDA-Accelerated FDTD Electromagnetic Solver with Autonomous GPU Code Optimization</div>
<div class="author">Levi Purdy</div>
<div class="date">May 5, 2026</div>
</div>

<div class="pagebreak"></div>

## Abstract

This project implemented and optimized a CUDA backend for openEMS, an open-source finite-difference time-domain (FDTD) electromagnetic solver. The goal was to replace the standard CPU FDTD engine with a drop-in `Engine_CUDA` backend that preserves the existing openEMS engine interface while accelerating the memory-bound Yee stencil on the NVIDIA RTX 4000 Ada GPU available on the Euler cluster. The initial CUDA prototype was correct but slow: at a 100³ cavity benchmark it required 48.7 ms per timestep, about 11x slower than the CPU baseline. Through a sequence of optimization passes, the solver improved to 1.793 ms per timestep at 100³, a 2.107x speedup over the 4-core standard openEMS CPU engine.

The most important technical result is that the limiting factor is not raw GPU kernel throughput. The CUDA voltage/current update kernels became reasonably fast after memory-layout and synchronization improvements, but openEMS extensions such as lumped ports, probes, and boundary conditions expect synchronous CPU-side access to field values every timestep. This creates a host/device interface bottleneck that dominates at larger grids. A later 100³-500³ scaling sweep showed that at 500³ the GPU kernels themselves require only about 67 ms per timestep, while the full CUDA timestep is about 3284 ms. The project therefore demonstrates both a working CUDA FDTD backend and a realistic HPC lesson: accelerating a legacy scientific code requires optimizing the application interface around the kernel, not only the kernel.

Link to Final Project git repo: <https://github.com/lpurdy01/repo759_public>

<div class="pagebreak"></div>

## Table of Contents

| Section | Page |
|---|---:|
| General information | 4 |
| 1. Problem statement | 4 |
| 2. Solution description | 5 |
| 3. Overview of results. Demonstration of your project | 8 |
| 4. Deliverables. Building & running your project | 13 |
| 5. Conclusions and Future Work | 13 |
| Attribution and AI Use | 15 |
| References | 16 |

<div class="pagebreak"></div>

## General information

- Name: Levi Purdy
- Email: lpurdy@wisc.edu
- Home department: Electrical & Computer Engineering
- Status: MS Student
- Teammate: None


- Open-source statement: I release the ME759 Final Project code as open source and under a BSD3 license for unfettered use of it by any interested party.

## Problem statement

openEMS is an open-source electromagnetic simulation package that uses the finite-difference time-domain method to solve Maxwell's equations on a Yee grid. It is useful for antenna design, RF circuits, PCB signal-integrity problems, and radar cross-section style simulations. My motivation for this project came from running into scaling limits while using open-source FDTD tools for aircraft scattering experiments. Those larger simulations can require hundreds of millions of grid cells and many thousands of timesteps, so a CPU-only workflow quickly becomes impractical.

The larger purpose was to extend my open-source RCS work at <https://github.com/lpurdy01/rcs>. That project showed that openEMS can provide meaningful spatial insight into UAV radar observability: for example, cavity structures can dominate backscatter in ways that are not obvious from geometry alone. It also exposed the scaling wall of volumetric FDTD. Useful RCS design studies need angle, frequency, polarization, material, and geometry sweeps, and increasing resolution quickly becomes an O(N³) memory and compute problem. For this final project to create a major new RCS capability, the CUDA backend would have needed a much larger jump, roughly on the order of 20x speedup plus multi-GPU scaling so that finer aircraft-scale grids became practical.

The main goal of the project was to implement a CUDA-accelerated FDTD engine for openEMS. The CUDA engine needed to satisfy the existing openEMS `Engine` interface so that normal openEMS simulations could select the GPU backend without rewriting the Python/MATLAB-facing problem setup code. The expected GPU-friendly part of the problem is the Yee stencil: every field cell can be updated mostly independently from neighboring field values, so the update has abundant parallelism. On paper this is an ideal CUDA workload.

The harder problem turned out to be the interface between openEMS and the engine. I chose openEMS because it already has robust simulation-construction infrastructure: geometry import, meshing, boundary conditions, ports, probes, and Python-driven workflows. A from-scratch FDTD engine that only supported the RCS use case could probably run much faster on a GPU, but it would lose much of the scientific and modeling infrastructure that made openEMS valuable in the first place. The openEMS extension system is designed around CPU-side engine callbacks. Lumped ports, probes, sources, and boundary-condition extensions call methods such as `GetVolt()`, `SetVolt()`, `GetCurr()`, and `SetCurr()` during every timestep. In the CPU engine those calls are simple array accesses. In a GPU engine they can force synchronization and host-device data movement. The project therefore became a study of both GPU stencil optimization and the cost of preserving a legacy scientific-code interface.

## Solution description

The core deliverable is `Engine_CUDA`, a CUDA implementation of the openEMS FDTD engine. It is implemented primarily in `openems_cuda/engine_cuda.cu` and `openems_cuda/engine_cuda.h`, with a CMake patch and setup scripts that integrate the new engine into the openEMS build. The engine keeps voltage and current field arrays on the GPU and launches CUDA kernels for the electric-field and magnetic-field updates. In openEMS terminology these are voltage and current updates, but physically they correspond to the staggered E and H updates of the Yee scheme.

![Figure 1. Project architecture: openEMS keeps the existing simulation front end while `Engine_CUDA` accelerates the Yee update on the GPU.](../../results/plots/fig_arch.png)

The main hardware target was the NVIDIA RTX 4000 Ada GPU on Euler. The large-scale CPU comparison used the standard openEMS CPU engine under a 4-core Slurm allocation on a dual-socket AMD EPYC 9254 node.

| Platform component | Report value |
|---|---|
| GPU | NVIDIA RTX 4000 Ada Generation |
| GPU memory | 20 GB class VRAM; sampled as 20475 MiB by `nvidia-smi` |
| GPU memory bandwidth | 360 GB/s nominal device DRAM bandwidth |
| GPU host link | PCIe 4.0 x16 |
| CPU comparison node | 2 x AMD EPYC 9254 24-Core Processor |
| CPU cores available on node | 48 physical cores / 96 hardware threads |
| CPU baseline used in large sweep | standard openEMS CPU engine, Slurm `--cpus-per-task=4` |

The field arrays use a flat memory layout where `z` is the fastest-varying dimension. A major optimization was to align the CUDA block layout with this memory order: `threadIdx.x` maps to `z`, so adjacent warp lanes access adjacent memory addresses. The best merged kernel combines:

- `dim3(32,4,4)` thread blocks aligned with coalesced `z` access.
- Shared-memory tiling for neighbor field values.
- `float2` coefficient arrays that combine pairs such as `(vv, vi)` and `(ii, iv)` into vectorized loads.

These choices are aimed at memory bandwidth rather than floating-point throughput, because the Yee stencil has low arithmetic intensity.

The implementation went through several memory-management strategies. Early versions used explicit pinned host/device shadow buffers and copied full field arrays between CPU and GPU. This was correct but dominated by PCIe traffic. A later version used CUDA Unified Memory; that initially regressed because prefetching pages to the CPU triggered expensive page migration. The best managed-memory version uses `cudaMemAdvise` to prefer GPU residency while allowing CPU access, so CPU reads can use direct remote access without migrating whole arrays back to the host.

The final merged optimization, `opt011_1`, adds a probe-gather fast path. During a short warm-up period, the engine records which field cells are accessed through `GetVolt()` and `GetCurr()`. After the registry is frozen, a small CUDA gather kernel reads only those registered cells and asynchronously copies a tiny buffer to pinned host memory. This avoids synchronizing the entire compute stream for the common 100³ AddLumpedPort benchmark. If a later access is not in the registry, the code falls back to the safe synchronization path.

Correctness and benchmarking were handled with a small test harness in `tests/`. The main correctness gate runs a CPU reference simulation and a CUDA simulation and compares HDF5 field outputs. The benchmark scripts run cavity and scaling problems on the Euler instruction partition. A Python/FastAPI gateway and Slurm templates were used during development so that optimization agents could submit jobs without ever running custom code on the Euler login node.

The report uses three benchmark classes:

- A sphere correctness case against a CPU reference field file.
- A 100³ `AddLumpedPort` cavity for optimization.
- A 100³-500³ cavity sweep to separate CUDA kernel cost from full openEMS timestep cost.

Unless otherwise noted, CPU and CUDA timings use openEMS solver iteration time; CUDA kernel subtotals are separate CUDA-event measurements and are not presented as end-to-end runtime.

An unusual part of this project is the agentic optimization workflow. I used LLM-powered coding agents to propose, implement, and benchmark CUDA optimizations. Each attempt was recorded in `proposals/`, and the human role was to review proposals, inspect results, and decide what should be merged. This produced a detailed optimization history from `opt001_1` through later Phase 3 and multi-GPU experiments.

![Figure 2. Manager/subagent workflow used in this repository. A worker first writes a proposal, the proposal is reviewed, and only then does the worker freerun code and benchmark jobs through the gateway and Slurm.](../../results/plots/fig10_agent_workflow.png)

The commit history is important context for interpreting that workflow. The repository already contained AI-collaboration rules, Euler safety procedures, lecture-context files, and CUDA performance-analysis infrastructure before the final project became autonomous. The first correctness-gated CUDA backend was completed before the dedicated swarm infrastructure; the swarm then accelerated the optimization loop. During the March 7-9 optimization burst, agents generated a dense sequence of proposals, implementations, benchmark runs, and merge/reject decisions that moved the CUDA backend from the slow first implementation toward the best `opt011_1` result. That same burst also exposed an economic limit. Due to a misunderstanding of how spend limits work with Anthropic's API I woke up to $460 of Anthropic API charges from an unconstrained freerun. Development then paused for an infrastructure redesign around subscription-aware runners, slot tracking, and better context management. Later opt016-opt020 work produced useful negative evidence, but fewer speedups, suggesting that the system had found most of the local kernel optimizations and was now blocked on deeper openEMS interface architecture.

![Figure 3. Development timeline from course/repo infrastructure through the main optimization burst, cost inflection, and later opt016-opt020 advanced attempts.](../../results/plots/fig9_commit_timeline.png)

## Overview of results. Demonstration of your project

The first CUDA engine established correctness but not performance. At 100³ and 1000 timesteps it ran in 48.7 ms per timestep, compared with roughly 4.3 ms per timestep for the CPU baseline. The first major correction was not a kernel optimization but an integration bug: the engine type was not being reset to `Engine::CUDA` after the parent-class initialization, so the openEMS dispatch macro routed extension calls to the wrong CPU-side buffers. Fixing that `m_type` bug made the CUDA engine behave as the active simulation engine and made later correctness tests meaningful.

After that point, the optimization history shows steady improvement:

| Iteration | CUDA ms/step | CPU ms/step | Speedup | Main change |
|---|---:|---:|---:|---|
| opt001_1 | 48.7 | 4.3 | 0.09x | First working engine; excessive PCIe traffic |
| opt003_1 | 5.236 | 4.475 | 0.85x | Fixed `m_type` dispatch bug; added timing |
| opt004_1 | 3.506 | 4.356 | 1.24x | Dirty-flag lazy synchronization |
| opt005_1 | 7.060 | 3.650 | 0.52x | Unified Memory regression |
| opt006_1 | 2.566 | 3.652 | 1.42x | `cudaMemAdvise` plus shared-memory tiling |
| opt007_1 | 1.875 | 3.625 | 1.93x | Coalesced `dim3(32,4,4)` layout and `float2` coefficients |
| opt008_1 | 1.993 | 3.986 | 2.00x | Deferred lazy synchronization |
| opt011_1 | 1.793 | 3.779 | 2.107x | Probe-gather kernel with 128-cell registry |

All merged optimization iterations passed the main field-comparison correctness gate with maximum relative error reported as 0.0 where the result was recorded. The repository also includes a demo Slurm script that runs a sphere correctness case against a committed CPU reference and then runs the 100³ cavity benchmark.

![Figure 4. Optimization history from the first working CUDA engine through the best merged `opt011_1` implementation.](../../results/plots/fig1_speedup_progression.png)

![Figure 5. Timing breakdown across optimization iterations. The early versions are dominated by host/device transfer and synchronization costs rather than stencil arithmetic.](../../results/plots/fig2_timing_breakdown.png)

The roofline model explains why the kernel work is memory-bound. For one Yee component update, the code performs only a few floating-point operations while reading and writing several field and coefficient values. The estimated arithmetic intensity is roughly 0.156 FLOP/byte without reuse, far below the RTX 4000 Ada ridge point. This means that improving FP32 peak utilization is not the right target; memory access patterns, coalescing, cache reuse, and avoiding host-device transfers matter much more.

![Figure 6. Roofline and bandwidth model for the 100³ benchmark. The stencil sits in the memory-bound region, so data movement dominates useful floating-point work.](../../results/plots/fig3_roofline.png)

The larger scaling study is the strongest evidence for the final project conclusion. I ran the standard 4-core openEMS CPU engine and the `opt011_1` CUDA engine at grid sizes from 100³ to 500³. The table below uses openEMS' own solver iteration timing, not Python setup time.

| Grid | CPU 4-core ms/step | CUDA opt011 ms/step | Speedup | CUDA kernel subtotal |
|---:|---:|---:|---:|---:|
| 100³ | 2.959 | 1.732 | 1.71x | 0.457 ms |
| 150³ | 11.450 | 6.842 | 1.67x | 1.431 ms |
| 200³ | 28.513 | 18.967 | 1.50x | 3.456 ms |
| 250³ | 55.382 | 51.176 | 1.08x | 8.653 ms |
| 300³ | 106.250 | 118.489 | 0.90x | 16.826 ms |
| 400³ | 215.000 | 1027.500 | 0.21x | 31.060 ms |
| 500³ | 447.500 | 3284.167 | 0.14x | 67.309 ms |

The important distinction is between the core FDTD update and the full openEMS timestep. The CUDA kernel subtotal is already much closer to the scale of speedup needed for the RCS goal than the end-to-end openEMS number suggests. For example, at 100³ the 4-core CPU timestep is 2.959 ms while the CUDA voltage/current kernels take 0.457 ms, a kernel-only ratio of about 6.5x. At 500³, the CPU timestep is 447.5 ms while the CUDA kernels take 67.3 ms, again about 6.6x for the core update even though the full CUDA timestep is 3284 ms. The roofline lower bound at 100³ suggests additional kernel headroom, but the larger point is that the GPU is moving the Yee stencil toward the right performance regime. The reason the project does not produce a 20x practical RCS capability jump is that the rest of openEMS still surrounds that fast core with CPU-side extension, boundary, and probe work.

![Figure 7. Large-grid CPU/CUDA scaling. CUDA is faster for the small benchmark, near parity around 250³, and slower for 300³ and above because interface overhead grows faster than the optimized kernels.](../../results/plots/fig6_large_scaling.png)

![Figure 8. CUDA kernel fraction in the large sweep. At 500³ the voltage/current kernels account for only about 2% of the measured CUDA timestep.](../../results/plots/fig7_kernel_fraction.png)

This shows a clear crossover. The CUDA engine is faster through about 200³, roughly tied near 250³, and then much slower at 300³ and above. The reason is not GPU memory capacity or kernel throughput. At 500³, the sampled GPU memory peak was under 9 GB on a 20 GB RTX 4000 Ada, and the kernels themselves took only about 67 ms per timestep. The full CUDA timestep took about 3284 ms. The missing time is the openEMS extension/interface path: boundary and probe logic still walks large numbers of cells through CPU-side callbacks, forcing synchronization and remote field access.

A 600³ CUDA run was OOM-killed during openEMS problem/operator setup before `Engine_CUDA` printed its initialization message. I therefore do not interpret that as the GPU running out of VRAM. Instead, it shows that the full openEMS setup path has its own memory pressure before the CUDA backend even begins.

![Figure 9. Estimated and sampled memory use. The 500³ run does not max out the RTX 4000 Ada; the 600³ failure occurred during openEMS setup before CUDA engine initialization.](../../results/plots/fig8_gpu_memory.png)

The project therefore has two results. First, for the smaller benchmark used during optimization, the CUDA backend achieved a real 2.107x speedup while preserving correctness. Second, for larger grids, the project found a scaling wall in the host-side extension architecture. That is a useful negative result: the next level of performance requires moving more of the openEMS extension and boundary-condition work onto the GPU, not simply tuning the Yee kernels further.

::: {.placeholder}
Euler demo output from the tested `scripts/demo.slurm` entry point:

```
Correctness (sphere, 16 x 16 x 16 cells):
  max_relative_error:           0.0 (bit-identical float32)
  result:                       PASS

Performance (cavity, 100 x 100 x 100 cells, 1000 steps):
  CPU (4 threads, SSE):         3.761 ms/step
  CUDA (RTX 4000 Ada):          2.292 ms/step
  Speedup:                      1.641x
```

This Slurm demo, job 351475 on `euler02`, validates the resulting CUDA backend but does not reproduce the full agentic design system. Replaying that workflow would require multiple Claude subscriptions, local runner state, gateway credentials, and more setup than is appropriate for a grading demo.
:::

## Deliverables. Building & running your project

The public project deliverable is the repository root. `README.md` is the authoritative build/run guide. The directory contains the CUDA engine integration, validation/benchmark harness, Euler Slurm scripts, optimization proposals, measured results, and report plots.

For an account where openEMS is already built at `~/opt/openEMS`, the quick demo is:

```bash
cd ~/repos/repo759_public/FinalProject
sbatch scripts/demo.slurm
```

The tested output from job 351475 on `euler02` showed bit-identical sphere correctness with `max_relative_error = 0.0` and a 100³ cavity speedup of 1.641x. The headline 2.107x result in the report was measured on `euler01`, which has the full RTX 4000 Ada configuration; the README notes that `euler02` uses an RTX 4000 SFF Ada and gives a lower but still positive speedup. For a fresh Euler setup, follow `README.md`; all compilation and simulation work must go through Slurm. The broader project includes proposal, review, gateway, and freerun infrastructure, but the demo focuses on the concrete CUDA backend produced by that system.

## Conclusions and Future Work

This project demonstrated that CUDA can accelerate the core FDTD update in openEMS, but also that kernel speed is only one part of accelerating a real scientific application. The best merged backend reduced 100³ timestep time from 48.7 ms in the first CUDA version to 1.793 ms in `opt011_1`, a 2.107x speedup over the 4-core CPU baseline. That improvement required:

- Correct engine dispatch.
- Less PCIe traffic and better managed-memory behavior.
- Shared-memory tiling, coalesced memory access, and vectorized coefficient loads.
- A probe-gather fast path for openEMS extension callbacks.

Relative to the RCS motivation, 2x is not enough; the original capability target was closer to tens of times faster plus multi-GPU scaling for higher-resolution aircraft studies. The project did not reach that target as a full openEMS workflow. However, the core CUDA kernels are roughly 6-7x faster than the 4-core CPU timestep in the large sweep, with roofline evidence for more headroom. The useful result is the diagnosis: kernel-level progress does not become a 20x application-level RCS capability jump because the limiting factor is the host-side openEMS plugin and extension infrastructure.

The main lesson is that preserving a CPU-oriented application interface can dominate the cost of a GPU backend. At 400³ and 500³, openEMS extension callbacks overwhelm the GPU kernel advantage, so the project succeeded at identifying the real bottleneck even though it did not deliver the hoped-for large-grid speedup.

The hardware used here also matters. The RTX 4000 Ada is a useful course GPU, but it is not the class of accelerator normally chosen for the largest electromagnetic simulation workloads. Better hardware would change the opportunity in two ways:

- An H100-class device could improve the memory-bandwidth-bound CUDA core and allow larger single-GPU grids before memory pressure appears.
- A DGX-style system could make domain decomposition and halo exchange more realistic through high-bandwidth GPU interconnect and a more coherent multi-GPU memory environment.

However, stronger hardware would mostly amplify the conclusion rather than erase it. If openEMS still forces scalar CPU-visible field access every timestep, a faster GPU will spend even more wall time waiting around the application interface. The best-case future path is both hardware and software: run the CUDA core on higher-bandwidth, larger-memory GPUs while redesigning the openEMS/RCS host API so boundaries, ports, probes, and near-to-far reductions remain GPU-resident.

The project used many ME759 topics directly: CUDA kernel programming, memory coalescing, shared memory, CPU/GPU memory hierarchy, Unified Memory, PCIe transfer costs, Slurm-based HPC workflow, correctness validation, CPU/GPU benchmarking, and roofline reasoning. It also reinforced a course-level lesson that performance engineering requires measurement. Several plausible optimizations regressed until benchmark data made the real bottleneck visible.

The opt016-opt020 and multi-GPU attempts produced useful failure evidence about boundary-plane transfers, synchronization races, and halo exchange correctness. The most important future work is:

- Move boundary conditions, lumped port accumulation, probe recording, near-to-far transforms, material updates, and reductions into GPU-resident dataflow.
- Revisit multi-GPU domain decomposition after halo exchange is correct.
- Collect Nsight Compute counters for measured DRAM traffic, L2 hit rate, occupancy, and stall reasons.

## Attribution and AI Use

This project was developed through human review and AI-assisted implementation. I, Levi Purdy, selected the project direction, reviewed proposals, made merge/reject decisions, ran and interpreted correctness and benchmark results, and am responsible for the final report content. Codex wrote most of the final report, but I guided and verified all work. AI agents helped propose optimization attempts, write CUDA and Python infrastructure, run Slurm-mediated benchmark workflows, summarize results, and draft/report figures.

The model mix changed over the project. Early architecture exploration and first-pass project planning used Claude Sonnet 4.5. Most CUDA optimization coding, proposal generation, and agentic freerun development used Claude Opus 4.6. Later CUDA reviews, report organization, plotting, and PDF assembly incorporated Codex, beginning with GPT-5.3-codex and finishing the report workflow with GPT-5.5. The repository retains the per-attempt proposal files and development artifacts that document this workflow, especially under `proposals/` and `results/`.

<div class="pagebreak"></div>

## References

[1] openEMS Project, open-source electromagnetic field solver. <https://www.openems.de/>

[2] CSXCAD, constructive solid geometry library used by openEMS. <https://www.openems.de/>

[3] NVIDIA, CUDA C++ Programming Guide. <https://docs.nvidia.com/cuda/cuda-c-programming-guide/>

[4] NVIDIA, RTX 4000 Ada Generation GPU specifications.

[5] ME/ECE/CS 759 lecture materials, University of Wisconsin-Madison, Spring 2026.

[6] Levi Purdy, RCS open-source radar cross-section simulation project. <https://github.com/lpurdy01/rcs>
