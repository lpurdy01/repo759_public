#!/usr/bin/env bash
# demo.slurm — CUDA-Accelerated FDTD Demo: correctness + performance
#
# Runs two demonstrations on the Euler GPU cluster:
#   1. Correctness:  CUDA sphere simulation compared against a committed CPU
#      reference (tests/reference/sphere_rcs_cpu.h5).  Pass = max_rel_err = 0.
#   2. Performance:  100-cube cavity benchmark (1000 steps), CPU vs CUDA.
#      Prints ms/step and speedup.
#
# Prerequisite: openEMS with the CUDA engine is installed at ~/opt/openEMS.
# For a fresh Euler account, run scripts/euler_setup.sh first.
#
# Submit from the repo root:
#   cd ~/repos/repo759_public/FinalProject
#   sbatch scripts/demo.slurm
#
# Output appears in slurm-JOBID.out in the submission directory.
#
#SBATCH --job-name=fdtd_cuda_demo
#SBATCH --partition=instruction
#SBATCH --time=00:20:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --gres=gpu:rtx4000ada:1

set -euo pipefail

# ── Paths (all relative to $HOME — no hardcoded usernames) ───────────────────
REPO="$HOME/repos/repo759_public"
TESTS="$REPO/FinalProject/tests"
REFERENCE="$TESTS/reference"
OPENEMS_INSTALL="$HOME/opt/openEMS"
OPENEMS_VENV="$OPENEMS_INSTALL/venv"
RESULTS_DIR="$HOME/openems_cuda_project/results/demo_$SLURM_JOB_ID"

mkdir -p "$RESULTS_DIR"

# ── Environment ───────────────────────────────────────────────────────────────
module load nvidia/cuda/12.5.0

export LD_LIBRARY_PATH="$OPENEMS_INSTALL/lib:${LD_LIBRARY_PATH:-}"

if [ ! -f "$OPENEMS_VENV/bin/activate" ]; then
    echo "ERROR: openEMS Python venv not found at $OPENEMS_VENV"
    echo "Run euler_setup.sh + euler_build.slurm + euler_python_install.slurm first."
    exit 1
fi
source "$OPENEMS_VENV/bin/activate"

# ── Header ────────────────────────────────────────────────────────────────────
echo "========================================================================"
echo " CUDA-Accelerated FDTD Demo"
echo " Public CUDA/openEMS reproducibility demo"
echo "========================================================================"
echo " Slurm job : $SLURM_JOB_ID"
echo " Node      : $(hostname)"
echo " Date      : $(date)"
echo " GPU       : $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader)"
echo " CUDA      : $(nvcc --version | grep release | awk '{print $5,$6}')"
echo " openEMS   : $(strings "$OPENEMS_INSTALL/lib/libopenEMS.so.0" 2>/dev/null | grep 'openEMS.*version' | head -1 || echo 'installed')"
echo " Commit    : $(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo 'unknown')"
echo "========================================================================"
echo ""

# ── Demo 1: Correctness ───────────────────────────────────────────────────────
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo " DEMO 1/2 — Correctness: CUDA sphere vs CPU reference"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo " Geometry : metal sphere (PEC, r=3cm) in a 16cm box, 16^3 Yee cells"
echo " Excitation: Gaussian 0-2 GHz via lumped port"
echo " Check    : CUDA field snapshots vs committed CPU reference at t=100,500,1000"
echo ""

if [ ! -f "$REFERENCE/sphere_rcs_cpu.h5" ]; then
    echo "ERROR: CPU reference not found: $REFERENCE/sphere_rcs_cpu.h5"
    echo "This file is committed to the repo. Did you clone correctly?"
    exit 1
fi

SPHERE_CUDA="$RESULTS_DIR/sphere_cuda.h5"
python3 "$TESTS/run_sphere.py" \
    --engine cuda \
    --output "$SPHERE_CUDA"
echo ""

python3 "$TESTS/validate.py" \
    --cpu  "$REFERENCE/sphere_rcs_cpu.h5" \
    --cuda "$SPHERE_CUDA" \
    --agent_id "demo" \
    --attempt 0 \
    --job_id "$SLURM_JOB_ID" \
    --commit "$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo unknown)" \
    --out "$RESULTS_DIR/correctness_result.json" || true

CORRECTNESS_PASS=$(python3 -c "import json; r=json.load(open('$RESULTS_DIR/correctness_result.json')); print('PASS' if r.get('pass') else 'FAIL')" 2>/dev/null || echo 'ERROR')
MAX_ERR=$(python3 -c "import json; r=json.load(open('$RESULTS_DIR/correctness_result.json')); print(r.get('max_relative_error', 'N/A'))" 2>/dev/null || echo 'N/A')
echo ""
echo " Correctness result: $CORRECTNESS_PASS"
echo "        max_rel_err: $MAX_ERR"
echo ""

# ── Demo 2: Performance ───────────────────────────────────────────────────────
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo " DEMO 2/2 — Performance: 100-cube cavity benchmark"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo " Grid     : 100 x 100 x 100 Yee cells (1 million cells)"
echo " Steps    : 1000 timesteps"
echo " Extension: AddLumpedPort (calls GetVolt once per step — real workload)"
echo " Measured : wall-clock ms/step for CPU (4 threads) and CUDA"
echo ""

python3 "$TESTS/bench.py" \
    --nx 100 --ny 100 --nz 100 --steps 1000 \
    --agent_id "demo" \
    --attempt 0 \
    --job_id "$SLURM_JOB_ID" \
    --commit "$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo unknown)" \
    --out "$RESULTS_DIR/bench_result.json"

CPU_MS=$(python3 -c "import json; r=json.load(open('$RESULTS_DIR/bench_result.json')); print(f\"{r['cpu_ms_per_step']:.3f}\")")
CUDA_MS=$(python3 -c "import json; r=json.load(open('$RESULTS_DIR/bench_result.json')); v=r.get('cuda_ms_per_step'); print(f'{v:.3f}' if v else 'N/A')")
SPEEDUP=$(python3 -c "import json; r=json.load(open('$RESULTS_DIR/bench_result.json')); v=r.get('speedup'); print(f'{v:.3f}x' if v else 'N/A')")

echo ""

# ── Summary ───────────────────────────────────────────────────────────────────
echo "========================================================================"
echo " RESULTS SUMMARY"
echo "========================================================================"
echo ""
echo " Correctness (sphere, 16^3 cells):"
printf "   %-30s %s\n" "max_relative_error:" "$MAX_ERR"
printf "   %-30s %s\n" "result:" "$CORRECTNESS_PASS"
echo ""
echo " Performance (cavity, 100^3 cells, 1000 steps):"
printf "   %-30s %s ms/step\n" "CPU (4 threads, SSE):" "$CPU_MS"
printf "   %-30s %s ms/step\n" "CUDA (RTX 4000 Ada):" "$CUDA_MS"
printf "   %-30s %s\n" "Speedup:" "$SPEEDUP"
echo ""
echo " Hardware: NVIDIA RTX 4000 Ada (SM 8.9, 360 GB/s, 20 GB VRAM)"
echo " Note: bottleneck is extension-framework sync (~1.3 ms/step fixed cost),"
echo "       not kernel throughput. Kernel-only ceiling is 7.4x at 100^3."
echo ""
echo " Results written to: $RESULTS_DIR/"
echo "========================================================================"

# Exit 1 if correctness failed
[ "$CORRECTNESS_PASS" = "PASS" ] || exit 1
