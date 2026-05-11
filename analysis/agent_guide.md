# Agent Guide: CUDA Performance Analysis on Euler

This document is written for AI agents executing the analysis pipeline.
Follow these steps in order. Each section includes what to look for and
how to interpret results.

---

## Prerequisites

Before running anything, verify:
1. You can SSH to Euler or another Slurm cluster.
2. Example CUDA source files exist in the target example directory.
3. Python 3.8+ is available on Euler (`module load anaconda`)
4. CUDA is available (`module load cuda`)

---

## Step 1: Theoretical Bounds (No GPU Required)

Run this locally first to understand what to expect before touching the cluster.

```bash
cd /path/to/repo759_public/analysis
python lib/theoretical.py
```

**What to read from the output:**

| Column | What it means |
|--------|---------------|
| `AI_tiled` | Arithmetic intensity in FLOP/byte. Compare to ridge point. |
| `Roof_tiled` | Maximum achievable GFLOPS under roofline model. |
| `Occ%` | Theoretical occupancy (100% is ideal, not always achievable). |
| `Bottleneck` | "compute-bound" or "memory-bound" — tells you which resource limits performance. |

**Expected values for A100 (FP32, ridge ≈ 12.6 FLOP/byte):**

AI for tiled matmul = `block_dim / sizeof(T)` FLOP/byte (independent of n).
All standard CUDA block sizes are **memory-bound on A100/V100** — the speedup
over naive matmul comes from reducing DRAM traffic by `block_dim×`, not from
crossing the compute ceiling.

| Configuration                    | Expected AI  | Expected bottleneck |
|----------------------------------|-------------|---------------------|
| `matmul naive, float32`          | ~0.25       | Memory-bound        |
| `matmul tiled, bd=16, float32`   | ~4.0        | Memory-bound        |
| `matmul tiled, bd=32, float32`   | ~8.0        | Memory-bound        |
| `matmul tiled, bd=16, float64`   | ~2.0        | Memory-bound        |
| `reduce, float32`                | ~0.5        | Memory-bound        |

If measured AI is much lower than expected (e.g., < 2.0 for bd=16 matmul),
re-check that shared memory is actually being used (add `ptxas -v` output
and check `smem` usage > 0).

---

## Step 2: Submit Profiling Job on Euler

```bash
# From the repo root on Euler:
sbatch analysis/example/profile.sh
```

Check job status:
```bash
squeue -u $USER
```

The job produces output in `analysis/example/ncu_results/`:
- `ncu_matmul_n*.csv` — per-kernel ncu metrics for matmul
- `ncu_reduce_N*.csv` — per-kernel ncu metrics for reduce
- `nsys_matmul.nsys-rep` — Nsight Systems timeline (open in Nsight UI)
- `gpu_info.txt` — which GPU was used

**Typical job duration: 20-40 minutes** (ncu overhead is ~10x normal runtime).

---

## Step 3: Run Analysis Pipeline

After the job completes:

```bash
python analysis/example/analyze.py \
    --ncu-dir analysis/example/ncu_results/ \
    --output analysis/example/report/
```

This generates:
```
analysis/example/report/
├── roofline.png       ← primary visualization
├── bandwidth.png      ← memory utilization
├── occupancy.png      ← CUDA occupancy per config
├── throughput.png     ← SM vs DRAM % of peak
├── summary.json       ← machine-readable all metrics
└── report.html        ← full developer report (open in browser)
```

---

## Step 4: Interpret summary.json

Read `analysis/example/report/summary.json`. Key fields:

```json
{
  "gpu": "NVIDIA A100 40GB PCIe",
  "ridge_point_fp32": 12.55,
  "kernels": [
    {
      "kernel": "matmul_kernel",
      "task": "matmul",
      "dtype": "float",
      "ai": 14.2,            ← arithmetic intensity (FLOP/byte)
      "sm_pct": 72.3,        ← SM throughput % of peak
      "dram_pct": 44.1,      ← DRAM bandwidth % of peak
      "occ_pct": 97.0,       ← warp occupancy %
      "duration_ms": 0.234,
      "bottleneck": "compute-bound",
      "efficiency_pct": 68.5 ← % of roofline ceiling achieved
    }
  ]
}
```

### Decision tree for interpreting each kernel:

```
Is efficiency_pct > 70%?
├── YES → Implementation is good. Note in analysis.
└── NO  → Investigate:
     │
     ├── Is bottleneck "compute-bound"?
     │   ├── sm_pct < 50%?  → Register spilling, warp divergence, or
     │   │                     insufficient parallelism. Check occupancy.
     │   └── sm_pct > 70%?  → Within range. cuBLAS comparison may show
     │                         gap from tensor cores (if available).
     │
     └── Is bottleneck "memory-bound"?
         ├── dram_pct < 40%? → Non-coalesced access pattern, or N too
         │                      small to saturate bandwidth.
         └── dram_pct > 60%? → Good utilization for memory-bound kernel.
```

### Specific example CUDA expectations:

**Tiled matmul (any n ≥ 1024, float/int):**
- Should be compute-bound (AI > ridge point)
- sm_pct should be 50-85%
- efficiency_pct > 50% is acceptable for a student implementation
- block_dim=16 vs block_dim=32: larger block_dim → higher AI → should be faster

**Parallel reduction (float, N ≥ 2^25):**
- Should be memory-bound (AI ≈ 0.25)
- dram_pct should be 40-80%
- threads_per_block=1024 usually faster than 256 for large N
- Multiple passes required for N > 2*tpb*num_SMs

---

## Step 5: Read the Roofline Plot

The file `roofline.png` shows:
- **Solid line**: roofline ceiling (memory slope + compute flat ceiling)
- **Star markers**: theoretical maximum positions for each kernel config
- **Circle/square/triangle markers**: actual measured kernel positions
- **Percentage annotations**: efficiency relative to roofline ceiling

**What to look for:**
1. Are measured points close to theoretical stars? (Close = good implementation)
2. Are memory-bound kernels on the slope (left side of ridge)?
3. Are compute-bound kernels near the flat ceiling (right of ridge)?
4. Large gap between theoretical and measured → optimization opportunity

---

## Step 6: Comparing Implementations

To compare two implementations (e.g., different block_dim values or
naive vs tiled matmul), use this workflow:

```python
import json

with open("analysis/example/report/summary.json") as f:
    data = json.load(f)

# Find matmul kernels at n=1024
matmul = [k for k in data["kernels"]
          if k["task"] == "matmul"
          and k["config"].get("n") == 1024]

# Sort by duration
matmul.sort(key=lambda k: k["duration_ms"] or float("inf"))

for k in matmul:
    print(f"bd={k['config']['block_dim']} {k['dtype']:6s}: "
          f"{k['duration_ms']:.3f}ms  "
          f"eff={k['efficiency_pct']:.0f}%  "
          f"{k['bottleneck']}")
```

**Interpretation criteria for "which implementation is better":**

| Criterion | Weight | Notes |
|-----------|--------|-------|
| `duration_ms` lower | High | Primary: wall-clock time matters |
| `efficiency_pct` higher | High | Closer to theoretical ceiling |
| `sm_pct` or `dram_pct` higher | Medium | Using hardware well |
| `occ_pct` higher | Low | Necessary but not sufficient |
| Correct output | Required | Check TestMatmul.out first |

---

## Common Failure Modes

### "ncu CSV file is empty / 0 kernels parsed"
- ncu may have failed silently. Check `example_profile_*.out` (SLURM log).
- Some GPUs require `--set full` or `--set roofline` instead of individual metrics.
- Try: `ncu --list-sets` to see available metric sets.
- Fallback: run `ncu --set roofline ./task1 1024 16 > ncu_fallback.csv`

### "ncu: permission denied / cannot profile"
- On some systems, ncu requires elevated permissions.
- Set `NV_NVTX_DISABLE=1 ncu ...` or ask sysadmin to set `/proc/sys/kernel/perf_event_paranoid`
- Workaround: use `nvprof` (older tool): `nvprof --csv ./task1 1024 16`

### "GPU not detected / wrong specs"
- Check `analysis/example/ncu_results/gpu_info.txt` for the actual GPU.
- Pass the correct GPU key explicitly: `--gpu v100_32gb`
- If GPU is not in `lib/gpu_specs.py`, add it following the existing format.

### "analyze.py import errors"
- Run from `analysis/` directory, or ensure `sys.path` is correct.
- Check: `module load anaconda && python -c "import numpy, matplotlib, pandas"`

### "Arithmetic intensity is None / 0 in summary.json"
- FP32 FLOP counters may not be available for all kernel types (e.g., int32 matmul).
- Check raw ncu CSV for available metrics.
- For int kernels, look at `int_mad_ops` instead of fp32 counters.

---

## Nsight Systems Timeline (nsys)

The `.nsys-rep` files contain full CUDA API timelines. They require the
Nsight Systems UI (`nsys-ui`) for interactive viewing. For text output:

```bash
# Timeline summary to text
nsys stats --report gputrace nsys_matmul.nsys-rep

# API call summary
nsys stats --report cudaapisum nsys_matmul.nsys-rep

# Check memory transfer time vs kernel time
nsys stats --report gputrace --format csv nsys_matmul.nsys-rep | \
  python3 -c "
import sys, csv
r = list(csv.DictReader(sys.stdin))
print('Memory copies:')
for row in r:
    if 'Memcpy' in row.get('Name', ''):
        print(f'  {row[\"Name\"]:30s}  {float(row.get(\"Duration\",0))/1e6:.3f} ms')
print('Kernels:')
for row in r:
    if 'matmul' in row.get('Name','').lower() or 'reduce' in row.get('Name','').lower():
        print(f'  {row[\"Name\"]:30s}  {float(row.get(\"Duration\",0))/1e6:.3f} ms')
"
```

**What to look for in nsys timeline:**
- Memory transfer time (H2D) vs kernel time: for small n, H2D may dominate
- Multiple kernel launches for reduce (multi-pass): expected behavior
- Gaps between kernels: synchronization overhead

---

## Quick Reference: Metric Meanings

| Metric | Range | Good value | What it measures |
|--------|-------|------------|-----------------|
| `sm_pct` | 0-100 | >70% | Compute pipeline utilization |
| `dram_pct` | 0-100 | >60% (mem-bound) | Memory bandwidth usage |
| `occ_pct` | 0-100 | >50% | Warp-level parallelism |
| `ai` | 0-∞ | >ridge (compute-bound) | FLOP per DRAM byte |
| `efficiency_pct` | 0-100 | >60% | % of roofline ceiling achieved |
| `duration_ms` | — | Lower = better | Actual wall-clock kernel time |

---

## Files Reference

| File | Purpose | Agent reads? |
|------|---------|-------------|
| `analysis/lib/gpu_specs.py` | GPU hardware database | Run standalone to detect GPU |
| `analysis/lib/theoretical.py` | Theoretical bounds | Run standalone for reference table |
| `analysis/lib/parse_ncu.py` | Parse ncu CSV output | Import in scripts |
| `analysis/lib/roofline.py` | Generate roofline plots | Import in scripts |
| `analysis/lib/report.py` | Generate HTML reports | Import in scripts |
| `analysis/example/profile.sh` | SLURM job script | Submit with sbatch |
| `analysis/example/analyze.py` | Main pipeline runner | Run after profile.sh |
| `analysis/example/report/summary.json` | All results | Primary output to read |
| `analysis/example/report/report.html` | Visual report | Open in browser |

---

## Checking Implementation Quality (Decision Summary)

After running the full pipeline, an agent should be able to answer:

1. **Is matmul correctly using tiling?**
   → Check: `ai_tiled ≈ block_dim` in theoretical.py output.
   → If `ai ≈ 1.0` in ncu data, tiling isn't working.

2. **Is matmul compute-bound as expected?**
   → Check: `sm_pct > dram_pct` in ncu data, and `bottleneck = "compute-bound"`.

3. **Is reduction reaching near-peak bandwidth?**
   → Check: `dram_pct > 50%` in ncu data for N ≥ 2^25.

4. **Does block_dim=16 vs block_dim=32 show expected behavior?**
   → Larger block_dim → higher AI → should be faster for large n.
   → But shared memory doubles, so occupancy may drop.

5. **Is the implementation good enough?**
   → `efficiency_pct > 50%` for both kernels = acceptable student implementation.
   → `efficiency_pct > 70%` = excellent.
   → `efficiency_pct < 30%` = likely a bug or fundamental algorithm issue.
