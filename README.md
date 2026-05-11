# repo759 Public Companion

This repository is the public companion to a private course repository used for
ME/CS/ECE 759-style high-performance computing work. The private repository
contained homework solutions, course-specific assignment documents, lecture
context, submissions, attribution records, and full agent transcripts. Those
materials are not all appropriate to redistribute publicly.

The goal of this public version is to preserve the spirit of the workflow:
reproducible Slurm-based HPC work, attributable human/AI collaboration,
transcript capture, profiling infrastructure, and the final CUDA/openEMS
project, without publishing homework solutions or course-only materials.

The workflow is described in [`docs/homework-workflow.md`](docs/homework-workflow.md).

## How to Read This Repo

There are two connected artifacts here:

1. `FinalProject/` is the concrete technical project: a CUDA backend for
   openEMS, validation and benchmark scripts, agentic optimization
   infrastructure, results, and the final report.
2. The top-level workflow folders show how the private course repo was organized
   so agent-assisted homework could remain grounded, attributable, auditable,
   and learning-preserving.

For a quick portfolio review, start with the final project README, then read the
homework workflow narrative:

- [`FinalProject/README.md`](FinalProject/README.md)
- [`docs/homework-workflow.md`](docs/homework-workflow.md)

## What This Showcases

- CUDA/HPC engineering: FDTD simulation work, Slurm execution, benchmarking,
  validation, and performance analysis.
- Agentic infrastructure: reusable scripts, repo memory, safety rules,
  transcript capture, and optimization orchestration.
- Academic-integrity design: explicit attribution templates and a public/private
  boundary that avoids redistributing course content.
- Context engineering: separating durable truth sources, distilled instructions,
  executable skills, feedback loops, and human review.

## Repository Map

- `FinalProject/` — the complete public CUDA/openEMS final project.
- `HWXX/` — placeholder showing how one homework directory was structured.
- `analysis/` — reusable profiling and roofline-analysis helpers from the
  private repo, with homework-specific targets omitted.
- `attribution/` — placeholder for per-assignment human/AI attribution records.
- `transcripts/` — placeholder for captured agent-session transcripts.
- `submissions/` — placeholder for private report/submission drafts.
- `scripts/` — workflow scripts used to cache transcripts, initialize homework,
  extract context, and export reports.
- `templates/` — public attribution and submission templates.
- `docs/` — public documentation for the workflow and what was omitted.
- `context_submodules/` — placeholders for course-context submodules. The
  general `CS_ECE_ME_759` course support repo is public; assignment specs and
  lecture extracts are not mirrored here.
- `AGENTS.md` and `CLAUDE.md` — sanitized examples of surface-level agent memory.

## Final Project

The publishable technical artifact is in [`FinalProject/`](FinalProject/).
It includes:

- CUDA `Engine_CUDA` source for openEMS;
- validation and benchmark harnesses;
- Slurm/Euler setup scripts;
- agentic optimization infrastructure;
- optimization proposal history;
- benchmark results and plots;
- the final report source and generated PDF.

Start with [`FinalProject/README.md`](FinalProject/README.md).

## What is Euler?

Euler is the University of Wisconsin-Madison College of Engineering HPC cluster
used for the original experiments. It provides Slurm, CUDA-capable GPU nodes,
shared home directories, and a module environment.

Euler is not part of openEMS or the CUDA backend. The scripts in this repository
are written for Euler because that is where the work was performed, but the
approach should be transportable to other Slurm-based GPU clusters with
site-specific edits to hostnames, partitions, GPU requests, module names, and
install paths.

The important portability rule is architectural: compile, benchmark, and run
custom simulation code through Slurm jobs on GPU compute nodes. The private
workflow avoided compiling on login nodes because that was required by Euler
policy, and it is also good practice on most shared clusters.

## What is intentionally omitted?

This public repo does not include:

- homework solution code;
- homework outputs, plots, PDFs, or Canvas submission drafts;
- assignment specifications copied from course handouts;
- lecture-context extracts;
- full per-homework transcripts;
- private account identifiers, logs, gateway databases, or local agent state.

Where those things existed in the private repository, this public repo keeps the
directory shape and adds a README explaining what would have been there.

## License

This repository is licensed under the BSD 3-Clause License. See
[`LICENSE`](LICENSE).

Upstream projects and external dependencies, including openEMS, CSXCAD, and any
public course support repositories, retain their own licenses.
