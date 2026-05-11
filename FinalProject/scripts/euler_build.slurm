#!/usr/bin/env bash
# euler_build.slurm — Build openEMS with CUDA support using Euler native modules.
#
# Uses module load (nvidia/cuda/12.5.0, cmake/4.1.2) instead of Singularity.
# cmake and nvcc are available natively on Euler compute nodes.
#
# Builds the full openEMS-Project (fparser → CSXCAD → openEMS) from the
# top-level CMakeLists.txt which handles dependency ordering automatically.
#
# GCC strategy:
#   - CC/CXX = system GCC 14.3.1 (/usr/bin/gcc) for C++ compilation + LINKING
#     (system libstdc++.so.6 has CXXABI_1.3.15, matching system boost/tinyxml)
#   - CMAKE_CUDA_HOST_COMPILER = gcc/13.2.0 (/opt/apps/gcc/.../13.2.0/bin/g++)
#     (nvcc 12.5 officially supports up to GCC 13; GCC 14 fails cmake CUDA check)
#   - CMAKE_CUDA_COMPILER explicitly set to /opt/apps/cuda/.../nvcc
#
# CUDA is enabled via cmake flags passed on the command line:
#   -DCMAKE_CUDA_COMPILER, -DCMAKE_CUDA_ARCHITECTURES=89  (RTX 4000 Ada, SM 8.9)
#
# Submit:
#   sbatch ~/repos/repo759_public/FinalProject/scripts/euler_build.slurm

#SBATCH --job-name=openems_build
#SBATCH --partition=instruction
#SBATCH --time=00:25:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --output=euler_build_%j.out

set -euo pipefail

EULER_HOME="${HOME}"
OPENEMS_PROJECT="$EULER_HOME/repos/openEMS-Project"
OPENEMS_BUILD="$EULER_HOME/repos/openEMS-Project/build"
OPENEMS_INSTALL="$EULER_HOME/opt/openEMS"

module load nvidia/cuda/12.5.0
module load cmake/4.1.2
# System GCC 14.3.1 for C/C++ compilation and linking (matches system boost/tinyxml).
# gcc/13.2.0 used only as nvcc host compiler (nvcc 12.5 officially supports GCC ≤13).
export CC=/usr/bin/gcc
export CXX=/usr/bin/g++
NVCC=/opt/apps/cuda/x86_64/12.5.0/default/bin/nvcc
GCC13=/opt/apps/gcc/x86_64/13.2.0/bin/g++

echo "================================================================"
echo " openEMS CUDA build — Slurm job $SLURM_JOB_ID"
echo " Node: $(hostname)"
echo " Date: $(date)"
echo " cmake: $(cmake --version | head -1)"
echo " nvcc:  $(nvcc --version | grep release)"
echo " gcc:   $(gcc --version | head -1)"
echo " Target: CUDA SM 8.9 (RTX 4000 Ada)"
echo "================================================================"
echo ""

if [ ! -d "$OPENEMS_PROJECT" ]; then
    echo "ERROR: openEMS-Project not found: $OPENEMS_PROJECT"
    echo "Run euler_setup.sh first to clone openEMS-Project."
    exit 1
fi

mkdir -p "$OPENEMS_BUILD"
mkdir -p "$OPENEMS_INSTALL"

# ── cmake configure (top-level: builds fparser → CSXCAD → openEMS) ───────────
# BUILD_APPCSXCAD=NO skips the Qt GUI components (AppCSXCAD, QCSXCAD).
# CUDA is enabled via openEMS/localConfig.cmake (CMAKE_CUDA_ARCHITECTURES=89).
echo "[1/2] cmake configure..."
cmake "$OPENEMS_PROJECT" \
    -B "$OPENEMS_BUILD" \
    -DCMAKE_INSTALL_PREFIX="$OPENEMS_INSTALL" \
    -DCMAKE_BUILD_TYPE=Release \
    -DBUILD_APPCSXCAD=NO \
    -DWITH_MPI=OFF \
    -DHDF5_ROOT=/opt/ohpc/pub/libs/gnu15/hdf5/1.14.6 \
    -DCMAKE_CUDA_COMPILER="$NVCC" \
    -DCMAKE_CUDA_HOST_COMPILER="$GCC13" \
    -DCMAKE_CUDA_ARCHITECTURES=89 \
    2>&1
echo ""

# ── cmake build + install ─────────────────────────────────────────────────────
echo "[2/2] cmake build + install ($SLURM_CPUS_PER_TASK threads)..."
cmake --build "$OPENEMS_BUILD" -j"$SLURM_CPUS_PER_TASK" 2>&1
cmake --install "$OPENEMS_BUILD" 2>&1
echo ""

# ── Smoke test ────────────────────────────────────────────────────────────────
echo "=== Smoke test ==="
OPENEMS_BIN="$OPENEMS_INSTALL/bin/openEMS"
if [ -f "$OPENEMS_BIN" ]; then
    echo "Binary present: $OPENEMS_BIN"
    "$OPENEMS_BIN" --help 2>&1 | head -5 || true
    echo ""
    echo "CUDA references in patched source files:"
    grep -c 'EngineType_CUDA\|Engine_CUDA' \
        "$OPENEMS_PROJECT/openEMS/openems.cpp" \
        "$OPENEMS_PROJECT/openEMS/openems.h" \
        2>/dev/null || true
else
    echo "ERROR: Binary not found after install: $OPENEMS_BIN"
    exit 1
fi

echo ""
echo "================================================================"
echo " Build complete."
echo " openEMS installed at: $OPENEMS_INSTALL"
echo ""
echo " Next step: euler_python_install.slurm (submitted by euler_setup.sh)"
echo "================================================================"
