# Proposal {agent_id}_{n}

**Agent:** {agent_id}
**Attempt:** {n}
**Date:** {YYYY-MM-DD}
**Branch:** agent/{agent_id}/attempt-{n}

---

## Hypothesis

What change are you making and why should it improve performance or correctness?

## Approach

Specific changes to `openems_cuda/engine_cuda.cu` (be concrete, not vague):
- [ ] Change 1
- [ ] Change 2

## Risk

What could go wrong or invalidate the result?

## Novelty

How does this differ from previous attempts? (cite agent IDs from INDEX.md)

---

## Results

*Filled in after freerun completes.*

**Gate 1 (local compile):** PASS / FAIL
**Gate 2 (cavity field comparison):** PASS / FAIL
- max_relative_error:
- mean_relative_error:

**Benchmark (100³, 1000 steps):**
- ms/step (CUDA):
- ms/step (CPU baseline, same job):
- Speedup:

**Slurm job ID:**
**Commit:**

## Post-mortem

What did you learn? What should the next agent try?
