# Agent Guidelines for repo759_public

This file is a public example of the surface-level memory used in the private
course repository. It tells an agent how to behave in the workspace before it
starts editing files or running commands.

## Core Philosophy

- Collaborative, not autonomous: work with the student and keep them in the loop.
- Learning-preserving: use automation for mechanical work, but keep conceptual
  explanations and final analysis grounded in the student's understanding.
- Traceable: record prompts, tool use, attribution, and generated artifacts.
- Cluster-safe: custom code runs through Slurm jobs on compute nodes, not login
  nodes.

## Public Repo Shape

- `FinalProject/`: complete public CUDA/openEMS project.
- `HWXX/`: representative homework directory placeholder.
- `context_submodules/`: ground-truth context placeholders.
- `docs/`: durable rules and workflow memory.
- `scripts/`: executable workflow processes.
- `templates/`: attribution and submission structure.
- `transcripts/`: action-trace placeholders.
- `attribution/`: task-by-task human/AI contribution records.

## Homework Workflow

1. Read durable context before acting.
2. Initialize the assignment structure with `scripts/cache_session.py`.
3. Develop locally in a flat `HWXX/` directory.
4. Transfer only necessary files to the Slurm cluster.
5. Run through `sbatch`, never directly on the login node.
6. Bring outputs back, plot/analyze locally, and verify results.
7. Update attribution and transcript records.
8. Leave conceptual explanations for student review and authorship.

## Public Boundary

Do not add homework solutions, assignment handouts, lecture extracts, private
submissions, full transcripts, logs, local databases, API keys, or account
identifiers to this public repo.
