#!/usr/bin/env bash
# euler_setup.sh — One-time login-node setup on Euler for a fresh account.
#
# EULER AUP COMPLIANCE:
#   Runs ONLY login-node-safe operations: git, cp, mkdir, sbatch.
#   No compilation, no custom code execution on the login node.
#   All compilation is submitted as euler_build.slurm (compute node).
#   All Python package installs are in euler_python_install.slurm (compute node).
#
# Usage — run on the Euler login node:
#   bash ~/repos/repo759_public/FinalProject/scripts/euler_setup.sh
#
# This script is idempotent — safe to re-run on an existing install.
#
# After this script completes (~1 min), two Slurm jobs are submitted:
#   euler_build.slurm          (~20 min) — cmake + nvcc build
#   euler_python_install.slurm (~20 min) — Python venv (starts after build)
#
# When both jobs complete, run the demo:
#   cd ~/repos/repo759_public/FinalProject
#   sbatch scripts/demo.slurm

set -euo pipefail

EULER_HOME="${HOME}"
REPO="$EULER_HOME/repos/repo759_public"
OPENEMS_PROJECT="$EULER_HOME/repos/openEMS-Project"
OPENEMS_SRC="$OPENEMS_PROJECT/openEMS"
CUDA_SRC="$REPO/FinalProject/openems_cuda"
SCRIPTS_DIR="$REPO/FinalProject/scripts"

# Locked commit — the openEMS-Project umbrella commit the patch was generated against.
# The openEMS submodule pointer in this commit resolves to 32c5c6b (v0.0.36-142-g32c5c6b).
# To update: re-generate openems.patch from the new commit and change this hash.
OPENEMS_PROJECT_COMMIT="a30587728affa4f8451e13819981899bd8ab6b64"

echo "================================================================"
echo " Euler one-time setup (login-node safe operations only)"
echo " User: $(whoami)   Home: $EULER_HOME"
echo " Date: $(date)"
echo "================================================================"
echo ""

# ── Validate environment ──────────────────────────────────────────────────────
if ! command -v sbatch &>/dev/null; then
    echo "ERROR: sbatch not found — are you on the Euler login node?"
    exit 1
fi

# ── 1. Clone or update the public CUDA project ───────────────────────────────
echo "[1/5] repo759_public..."
mkdir -p "$EULER_HOME/repos"
if [ -d "$REPO/.git" ]; then
    echo "      Git clone present — pulling latest..."
    git -C "$REPO" pull --quiet
elif [ -d "$REPO/FinalProject/openems_cuda" ]; then
    echo "      Directory present (not a git clone — using as-is)."
    echo "      Tip: 'git clone <url> $REPO' to enable git pull."
else
    # Allow override via env var for forks / different usernames
    REPO_URL="${REPO759_PUBLIC_URL:-https://github.com/lpurdy01/repo759_public.git}"
    echo "      Cloning from $REPO_URL ..."
    git clone "$REPO_URL" "$REPO"
fi
echo ""

# ── 2. Clone or update openEMS-Project ───────────────────────────────────────
echo "[2/5] openEMS-Project..."
if [ -d "$OPENEMS_PROJECT/.git" ]; then
    echo "      Already present — fetching and checking out locked commit..."
    git -C "$OPENEMS_PROJECT" fetch --quiet
else
    echo "      Cloning openEMS-Project (~200 MB)..."
    git clone https://github.com/thliebig/openEMS-Project.git "$OPENEMS_PROJECT"
fi
echo "      Checking out locked commit $OPENEMS_PROJECT_COMMIT ..."
git -C "$OPENEMS_PROJECT" checkout --quiet "$OPENEMS_PROJECT_COMMIT"
git -C "$OPENEMS_PROJECT" submodule update --init --recursive --quiet
echo "      openEMS submodule: $(git -C "$OPENEMS_SRC" rev-parse --short HEAD) ($(git -C "$OPENEMS_SRC" describe --tags --always))"
echo ""

# ── 3. Copy Engine_CUDA source files into openEMS/FDTD/ ──────────────────────
# These files are not in the upstream openEMS-Project repo; they live in
# repo759_public/FinalProject/openems_cuda/ and are copied here each run to
# pick up any changes (cp is idempotent).
echo "[3/5] Copying Engine_CUDA source files → openEMS/FDTD/ ..."
cp "$CUDA_SRC/engine_cuda.h"             "$OPENEMS_SRC/FDTD/engine_cuda.h"
cp "$CUDA_SRC/engine_cuda.cu"            "$OPENEMS_SRC/FDTD/engine_cuda.cu"
# VTK no-op stub — used when VTK is not found on the build node
cp "$CUDA_SRC/vtk_file_writer_novtk.cpp" "$OPENEMS_SRC/tools/vtk_file_writer_novtk.cpp"
echo "      engine_cuda.{h,cu} → FDTD/"
echo "      vtk_file_writer_novtk.cpp → tools/"
echo ""

# ── 4. Apply openEMS source patch ────────────────────────────────────────────
# Patches: CMakeLists (VTK optional + CUDA link), FDTD/CMakeLists (CUDA sources),
#          engine.h (CUDA enum), openems.{h,cpp} (CUDA engine selection),
#          FDTD/operator.h (SetEngine), engine_extension_dispatcher.h (CUDA dispatch),
#          engine_ext_dispersive.cpp (CUDA include), tools/CMakeLists (novtk stub)
echo "[4/5] Applying openEMS CUDA patch..."
PATCH="$CUDA_SRC/openems.patch"
cd "$OPENEMS_SRC"

# Check if patch is already fully applied (reverse check succeeds → already applied)
if git apply --check --reverse "$PATCH" 2>/dev/null; then
    echo "      Patch already applied — skipping."
else
    # Verify patch applies cleanly before touching anything
    if git apply --check "$PATCH" 2>&1; then
        git apply "$PATCH"
        echo "      Patch applied successfully."
    else
        echo ""
        echo "  WARNING: Patch does not apply cleanly."
        echo "  This usually means openEMS-Project was updated upstream and the patch"
        echo "  needs to be regenerated. Attempting 3-way merge..."
        if git apply --3way "$PATCH" 2>&1; then
            echo "      3-way merge succeeded."
        else
            echo ""
            echo "  ERROR: Could not apply patch. Manual intervention required."
            echo "  Run: cd $OPENEMS_SRC && git diff HEAD"
            echo "  Then update $PATCH from the working Euler install."
            exit 1
        fi
    fi
fi
echo ""

# ── 5. Submit Slurm build jobs ────────────────────────────────────────────────
echo "[5/5] Submitting build jobs..."
mkdir -p "$EULER_HOME/openems_cuda_project/logs"

BUILD_JOB_ID=$(sbatch --parsable \
    --output="$EULER_HOME/openems_cuda_project/logs/euler_build_%j.out" \
    "$SCRIPTS_DIR/euler_build.slurm")
echo "      euler_build.slurm    → job $BUILD_JOB_ID  (~20 min)"

PYTHON_JOB_ID=$(sbatch --parsable \
    --output="$EULER_HOME/openems_cuda_project/logs/euler_python_install_%j.out" \
    --dependency=afterok:"$BUILD_JOB_ID" \
    "$SCRIPTS_DIR/euler_python_install.slurm")
echo "      euler_python_install → job $PYTHON_JOB_ID  (after build, ~20 min)"

echo ""
echo "================================================================"
echo " Setup complete."
echo ""
echo " Monitor:  squeue -u $USER"
echo " Build:    tail -f $EULER_HOME/openems_cuda_project/logs/euler_build_${BUILD_JOB_ID}.out"
echo " Python:   tail -f $EULER_HOME/openems_cuda_project/logs/euler_python_install_${PYTHON_JOB_ID}.out"
echo ""
echo " When both jobs finish (~40 min total):"
echo "   cd ~/repos/repo759_public/FinalProject"
echo "   sbatch scripts/demo.slurm"
echo "================================================================"
